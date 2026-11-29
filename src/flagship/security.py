"""Identity and link authentication for the synthetic platform."""

import base64
import binascii
import hashlib
import hmac
import json
import os
import time
from contextvars import ContextVar
from typing import Annotated, Literal

from pydantic import Field, ValidationError

from flagship.contracts import Contract, Domain
from flagship.settings import DOMAINS

Subject = Literal["demo-alex", "demo-jamie"]
Service = Literal["gateway", "accounts", "payments", "support", "mcp"]
DEMO_TOKENS: dict[str, Subject] = {"demo-alex": "demo-alex", "demo-jamie": "demo-jamie"}


class Claims(Contract):
    subject: Subject
    caller: Literal["gateway", "accounts", "payments", "support"]
    audience: Literal["accounts", "payments", "support", "mcp"]
    deadline_ms: Annotated[int, Field(strict=True, gt=0)]

    def remaining(self) -> float:
        return max(0.0, self.deadline_ms / 1000 - time.time())


identity: ContextVar[Claims] = ContextVar("identity")


def _encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii")


class LinkAuth:
    def __init__(self, role: Service, demo: bool) -> None:
        pairs = [
            (caller, target)
            for domain in DOMAINS
            for caller, target in (("gateway", domain), (domain, "mcp"))
            if role in (caller, target)
        ]
        self.keys: dict[tuple[str, str], bytes] = {}
        for caller, target in pairs:
            name = f"FLAGSHIP_KEY_{caller.upper()}_{target.upper()}"
            secret = os.getenv(name)
            if secret is None and demo:
                self.keys[caller, target] = hashlib.sha256(name.encode()).digest()
                continue
            if secret is None or len(secret.encode()) < 32:
                raise ValueError(f"Set {name} to at least 32 bytes")
            self.keys[caller, target] = secret.encode()
        if len(self.keys) != len(set(self.keys.values())):
            raise ValueError("Configure distinct link keys")

    def sign(self, claims: Claims) -> str:
        key = self.keys[claims.caller, claims.audience]
        payload = _encode(claims.model_dump_json().encode())
        return f"{payload}.{_encode(hmac.digest(key, payload.encode(), 'sha256'))}"

    def verify(self, header: str, audience: Domain | Literal["mcp"]) -> Claims | None:
        if not header.startswith("Bearer ") or len(header) > 512:
            return None
        try:
            payload, signature = header.removeprefix("Bearer ").split(".")
            claims = Claims.model_validate_json(
                base64.b64decode(payload, altchars=b"-_", validate=True)
            )
            key = self.keys[claims.caller, audience]
            expected = _encode(hmac.digest(key, payload.encode("ascii"), "sha256"))
            if (
                claims.audience == audience
                and hmac.compare_digest(expected, signature)
                and 0 < claims.remaining() <= 16
            ):
                return claims
        except (KeyError, ValueError, TypeError, ValidationError, binascii.Error):
            return None
        return None


class CustomerAuth:
    def __init__(self, demo: bool) -> None:
        self.tokens = DEMO_TOKENS
        if not demo:
            secrets = json.loads(os.environ["FLAGSHIP_CUSTOMER_TOKENS"])
            if (
                not isinstance(secrets, dict)
                or set(secrets) != set(DEMO_TOKENS)
                or any(not isinstance(value, str) or len(value) < 32 for value in secrets.values())
                or len(set(secrets.values())) != len(DEMO_TOKENS)
            ):
                raise ValueError(
                    "Configure two distinct synthetic customer tokens of 32+ characters"
                )
            self.tokens = {secrets[subject]: identity for subject, identity in DEMO_TOKENS.items()}

    def authenticate(self, header: str) -> Subject | None:
        prefix, _, token = header.partition(" ")
        if prefix != "Bearer" or len(token) > 512:
            return None
        for candidate, subject in self.tokens.items():
            if hmac.compare_digest(token.encode(), candidate.encode()):
                return subject
        return None
