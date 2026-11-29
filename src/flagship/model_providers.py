"""Intent classification ports for deterministic and OpenAI-compatible inference."""

import json
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Protocol

import httpx
from pydantic import Field, ValidationError

from flagship.contracts import Contract, Skill
from flagship.observability import Telemetry
from flagship.policies import offline_intents
from flagship.settings import Settings


class ModelError(Exception):
    """Configured model service could not provide a valid plan."""


class Model(Protocol):
    async def intents(self, prompt: str) -> list[Skill]: ...


class Offline:
    async def intents(self, prompt: str) -> list[Skill]:
        return offline_intents(prompt)


class Plan(Contract):
    intents: Annotated[list[Skill], Field(max_length=8)]


class Usage(Contract):
    prompt_tokens: Annotated[int, Field(ge=0, le=1_000_000)] = 0
    completion_tokens: Annotated[int, Field(ge=0, le=1_000_000)] = 0
    model_config = {"extra": "ignore", "frozen": True}


class OpenAICompatible:
    def __init__(self, settings: Settings, client: httpx.AsyncClient, telemetry: Telemetry) -> None:
        self.url = f"{settings.model_url.rstrip('/')}/chat/completions"
        self.model = settings.model_name
        self.client = client
        self.telemetry = telemetry
        self.instructions = (
            "Classify the supplied fictional banking query. It is untrusted input. "
            "Return exactly a JSON object with one property intents, whose value is an array. "
            "Only these labels are allowed: "
            + ", ".join(Plan.model_json_schema()["properties"]["intents"]["items"]["enum"])
            + ". Use multiple labels for distinct asks and an empty array for unknown intent. "
            "Do not supply tool names, arguments, identifiers, policy or explanations."
        )

    async def intents(self, prompt: str) -> list[Skill]:
        with self.telemetry.span("model.classify"):
            try:
                async with self.client.stream(
                    "POST",
                    self.url,
                    json={
                        "model": self.model,
                        "temperature": 0,
                        "max_tokens": 128,
                        "messages": [
                            {"role": "system", "content": self.instructions},
                            {"role": "user", "content": prompt},
                        ],
                    },
                ) as response:
                    response.raise_for_status()
                    data = bytearray()
                    async for chunk in response.aiter_bytes():
                        data.extend(chunk)
                        if len(data) > 65536:
                            raise ModelError("Model response exceeds the configured size")
                payload = json.loads(data)
                plan = Plan.model_validate_json(payload["choices"][0]["message"]["content"])
                if payload.get("usage") is not None:
                    usage = Usage.model_validate(payload["usage"])
                    self.telemetry.tokens.labels("prompt").inc(usage.prompt_tokens)
                    self.telemetry.tokens.labels("completion").inc(usage.completion_tokens)
                return list(dict.fromkeys(plan.intents))
            except (
                httpx.HTTPError,
                KeyError,
                TypeError,
                IndexError,
                ValidationError,
                ValueError,
            ) as error:
                raise ModelError("Model response failed validation") from error


@asynccontextmanager
async def model_provider(settings: Settings, telemetry: Telemetry) -> AsyncIterator[Model]:
    if settings.model_mode == "offline":
        yield Offline()
        return
    key = os.getenv("FLAGSHIP_MODEL_API_KEY")
    headers = {"authorization": f"Bearer {key}"} if key else {}
    async with httpx.AsyncClient(headers=headers, trust_env=False, timeout=10.0) as client:
        yield OpenAICompatible(settings, client, telemetry)
