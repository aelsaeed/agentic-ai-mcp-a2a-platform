"""Explicit environment configuration and bounded routing policy."""

import ipaddress
import os
from pathlib import Path
from typing import Annotated, Literal, Self
from urllib.parse import urlsplit

from pydantic import BaseModel, Field, model_validator

from flagship.contracts import MAX_DEADLINE_MS, Domain

DOMAINS: tuple[Domain, ...] = ("accounts", "payments", "support")
DEFAULT_URLS: dict[str, str] = {
    "gateway": "http://127.0.0.1:8090",
    "accounts": "http://127.0.0.1:8091",
    "payments": "http://127.0.0.1:8092",
    "support": "http://127.0.0.1:8093",
    "mcp": "http://127.0.0.1:8094",
}


class RoutingPolicy(BaseModel):
    model_config = {"extra": "forbid", "frozen": True}
    enabled_domains: list[Domain] = Field(default_factory=lambda: list(DOMAINS))
    max_skills: Annotated[int, Field(ge=1, le=8)] = 5
    default_timeout_ms: Annotated[int, Field(ge=150, le=MAX_DEADLINE_MS)] = 3500
    attempt_ms: Annotated[int, Field(ge=75, le=MAX_DEADLINE_MS - 20)] = 1100
    cancel_ms: Annotated[int, Field(ge=20, le=500)] = 100
    connect_ms: Annotated[int, Field(ge=20, le=2000)] = 250
    retry_base_ms: Annotated[int, Field(ge=1, le=200)] = 25
    retries: Annotated[int, Field(ge=0, le=2)] = 1
    concurrency: Annotated[int, Field(ge=1, le=256)] = 32
    parallel: Annotated[int, Field(ge=1, le=8)] = 4

    @model_validator(mode="after")
    def budget_relationships(self) -> Self:
        backoff_ms = self.retry_base_ms * (2**self.retries - 1)
        scheduled = self.attempt_ms * (self.retries + 1) + self.cancel_ms + backoff_ms
        if self.connect_ms > self.attempt_ms or scheduled > self.default_timeout_ms:
            raise ValueError(
                "Connection, attempts, backoff and cleanup must fit the default deadline"
            )
        return self


def service_url(url: str, *, local_only: bool = False) -> str:
    parsed = urlsplit(url)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Expected an HTTP(S) service URL without credentials or query data")
    if local_only and parsed.hostname != "localhost":
        try:
            if ipaddress.ip_address(parsed.hostname).is_loopback:
                return url.rstrip("/")
        except ValueError:
            pass
        raise ValueError("Fault injection requires loopback URLs")
    return url.rstrip("/")


class Settings(BaseModel):
    model_config = {"extra": "forbid", "frozen": True}
    urls: dict[str, str] = Field(default_factory=lambda: DEFAULT_URLS.copy())
    routing: RoutingPolicy = Field(default_factory=RoutingPolicy)
    model_mode: Literal["offline", "openai"] = "offline"
    model_url: str = "http://127.0.0.1:11434/v1"
    model_name: str = "local-model"
    model_format: Literal["json_schema", "json_object"] = "json_schema"
    mode: Literal["demo", "secured"] = "secured"
    credentials_path: Path | None = None
    faults: bool = False
    fault_delay_ms: Annotated[int, Field(ge=0, le=10000)] = 0
    fault_target: Literal["", "accounts", "payments", "support", "mcp"] = ""
    fault_kind: Literal["", "delay", "fail_once", "unavailable"] = ""

    @model_validator(mode="after")
    def validate_urls(self) -> Self:
        if self.urls.keys() != DEFAULT_URLS.keys():
            raise ValueError("Expected one URL for each of the five services")
        for url in self.urls.values():
            if urlsplit(service_url(url, local_only=self.faults)).path not in {"", "/"}:
                raise ValueError("Service URLs must be origins")
        service_url(self.model_url)
        if self.faults and self.mode != "demo":
            raise ValueError("Fault injection is available only in demo mode")
        if not self.faults and (self.fault_target or self.fault_kind or self.fault_delay_ms):
            raise ValueError("Fault injection must be explicitly enabled")
        return self

    @classmethod
    def from_env(cls, mode: Literal["demo", "secured"] | None = None) -> Self:
        return cls.model_validate(
            {
                "urls": {
                    role: os.getenv(f"FLAGSHIP_{role.upper()}_URL", default).rstrip("/")
                    for role, default in DEFAULT_URLS.items()
                },
                "routing": RoutingPolicy.model_validate_json(os.getenv("FLAGSHIP_ROUTING") or "{}"),
                "model_mode": os.getenv("FLAGSHIP_MODEL_MODE", "offline"),
                "model_url": os.getenv("FLAGSHIP_MODEL_URL", "http://127.0.0.1:11434/v1"),
                "model_name": os.getenv("FLAGSHIP_MODEL_NAME", "local-model"),
                "model_format": os.getenv("FLAGSHIP_MODEL_FORMAT", "json_schema"),
                "mode": mode or os.getenv("FLAGSHIP_MODE", "secured"),
                "credentials_path": os.getenv("FLAGSHIP_CREDENTIALS") or None,
                "faults": os.getenv("FLAGSHIP_FAULTS") == "1",
                "fault_target": os.getenv("FLAGSHIP_FAULT_TARGET", ""),
                "fault_kind": os.getenv("FLAGSHIP_FAULT_KIND", ""),
                "fault_delay_ms": os.getenv("FLAGSHIP_FAULT_DELAY_MS", "0"),
            }
        )
