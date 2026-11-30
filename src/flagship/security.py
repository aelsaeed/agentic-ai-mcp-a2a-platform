"""Customer identity and one-use Ed25519 workload proofs."""

import hashlib
import hmac
import json
import math
import os
import secrets
import sys
import time
from contextvars import ContextVar
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal, Protocol, cast
from uuid import uuid4

import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
    PublicFormat,
    load_pem_private_key,
    load_pem_public_key,
)
from pydantic import Field, StringConstraints, TypeAdapter, ValidationError

from flagship.contracts import MAX_DEADLINE_MS, Contract, Domain
from flagship.fixtures import DEMO_TOKENS, PRIMARY_ALIAS
from flagship.settings import DOMAINS

Subject = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9_-]{1,128}$")]
Service = Literal["gateway", "accounts", "payments", "support", "mcp"]
SERVICES: tuple[Service, ...] = ("gateway", *DOMAINS, "mcp")
LINKS = tuple(
    f"{caller}:{target}"
    for domain in DOMAINS
    for caller, target in (("gateway", domain), (domain, "mcp"))
)
PROOF_TTL_S = 5
MAX_REPLAY_ENTRIES = 8192
_subject = TypeAdapter(Subject)


class Claims(Contract):
    subject: Subject
    caller: Literal["gateway", "accounts", "payments", "support"]
    audience: Literal["accounts", "payments", "support", "mcp"]
    deadline_ms: Annotated[int, Field(strict=True, gt=0, le=253402300799999)]

    def remaining(self) -> float:
        return max(0.0, self.deadline_ms / 1000 - time.time())


class Binding(Contract):
    method: str
    path: str
    body_sha256: str

    @classmethod
    def http(cls, method: str, path: str, body: bytes) -> "Binding":
        return cls(method=method, path=path, body_sha256=digest(body))


class Credentials(Contract):
    role: Service
    outgoing: dict[str, str] = Field(default_factory=dict)
    incoming: dict[str, str] = Field(default_factory=dict)
    customer_digests: dict[Subject, str] = Field(default_factory=dict)
    ops_digest: str = ""


identity: ContextVar[Claims] = ContextVar("identity")
outbound: ContextVar[tuple["LinkAuth", Claims] | None] = ContextVar("outbound", default=None)


def digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def credentials(role: Service, path: Path | None) -> Credentials:
    if path is None:
        raise ValueError("Secured mode requires FLAGSHIP_CREDENTIALS or --credentials")
    target = path / f"{role}.json" if path.is_dir() else path
    document = Credentials.model_validate_json(target.read_text(encoding="utf-8"))
    if document.role != role or (
        set(document.outgoing) != {pair for pair in LINKS if pair.split(":")[0] == role}
        or set(document.incoming) != {pair for pair in LINKS if pair.split(":")[1] == role}
    ):
        raise ValueError("Workload credentials must match the service and its allowed links")
    if any(len(item) != 64 for item in [document.ops_digest, *document.customer_digests.values()]):
        raise ValueError("Expected hashed operational and customer credentials")
    return document


@lru_cache(maxsize=len(LINKS))
def demo_key(link: str) -> Ed25519PrivateKey:
    return Ed25519PrivateKey.generate()


class ReplayWindow:
    def __init__(self) -> None:
        self.seen: dict[str, int] = {}
        self.clean_after = 0

    def accept(self, nonce: str, expires: int, now: int) -> bool:
        if now >= self.clean_after:
            self.seen = {key: expiry for key, expiry in self.seen.items() if expiry > now}
            self.clean_after = now + 1
        if nonce in self.seen or len(self.seen) >= MAX_REPLAY_ENTRIES:
            return False
        self.seen[nonce] = expires
        return True


class LinkAuth:
    def __init__(self, role: Service, demo: bool, path: Path | None = None) -> None:
        self.role = role
        self.signing: dict[str, Ed25519PrivateKey] = {}
        self.verifying: dict[str, Ed25519PublicKey] = {}
        self.replay = ReplayWindow()
        if demo:
            for pair in LINKS:
                caller, audience = pair.split(":")
                if caller == role:
                    self.signing[pair] = demo_key(pair)
                if audience == role:
                    self.verifying[pair] = demo_key(pair).public_key()
        else:
            configuration = credentials(role, path)
            for link, value in configuration.outgoing.items():
                try:
                    signing = load_pem_private_key(value.encode(), password=None)
                except (TypeError, ValueError):
                    # The parser's message may describe key material, so replace it.
                    raise ValueError(f"Unreadable signing key for link {link}") from None
                if not isinstance(signing, Ed25519PrivateKey):
                    raise ValueError("Expected an Ed25519 signing key")
                self.signing[link] = signing
            for link, value in configuration.incoming.items():
                try:
                    public = load_pem_public_key(value.encode())
                except (TypeError, ValueError):
                    raise ValueError(f"Unreadable verification key for link {link}") from None
                if not isinstance(public, Ed25519PublicKey):
                    raise ValueError("Expected an Ed25519 verification key")
                self.verifying[link] = public

    def sign(self, claims: Claims, binding: Binding) -> str:
        now = int(time.time())
        link = f"{claims.caller}:{claims.audience}"
        return jwt.encode(
            {
                "iss": claims.caller,
                "aud": claims.audience,
                "sub": claims.subject,
                "iat": now,
                "exp": min(now + PROOF_TTL_S, math.ceil(claims.deadline_ms / 1000)),
                "jti": uuid4().hex,
                "dl": claims.deadline_ms,
                "req": binding.model_dump(),
            },
            self.signing[link],
            algorithm="EdDSA",
        )

    def verify(
        self,
        header: str,
        audience: Domain | Literal["mcp"],
        binding: Binding,
    ) -> Claims | None:
        token = bearer(header, maximum=2048)
        if token is None or audience != self.role:
            return None
        try:
            unsigned = jwt.decode(token, options={"verify_signature": False})
            issuer = unsigned["iss"]
            key = self.verifying[f"{issuer}:{audience}"]
            payload = jwt.decode(
                token,
                key,
                algorithms=["EdDSA"],
                audience=audience,
                issuer=issuer,
                options={"require": ["iat", "exp", "iss", "aud", "sub", "jti", "dl", "req"]},
            )
            claims = Claims.model_validate(
                {
                    "caller": payload["iss"],
                    "audience": payload["aud"],
                    "subject": payload["sub"],
                    "deadline_ms": payload["dl"],
                }
            )
            nonce, issued, expires = payload["jti"], payload["iat"], payload["exp"]
            if not (
                isinstance(nonce, str)
                and len(nonce) == 32
                and type(issued) is int
                and type(expires) is int
                and 0 < expires - issued <= PROOF_TTL_S
                and 0 < claims.remaining() <= MAX_DEADLINE_MS / 1000 + 1
            ):
                return None
            if Binding.model_validate(payload["req"]) == binding and self.replay.accept(
                nonce, expires, int(time.time())
            ):
                return claims
        except (KeyError, TypeError, ValueError, jwt.InvalidTokenError, ValidationError):
            return None
        return None


def bearer(header: str, maximum: int = 4096) -> str | None:
    prefix, _, token = header.partition(" ")
    return token if prefix.lower() == "bearer" and 0 < len(token) <= maximum else None


class IdentityProvider(Protocol):
    def authenticate(self, header: str) -> Subject | None: ...


class StaticIdentity:
    def __init__(self, customer_digests: dict[Subject, str]) -> None:
        self.customer_digests = customer_digests

    def authenticate(self, header: str) -> Subject | None:
        token = bearer(header)
        if token is not None:
            fingerprint = digest(token.encode())
            for subject, expected in self.customer_digests.items():
                if hmac.compare_digest(fingerprint, expected):
                    return subject
        return None


class JwtIdentity:
    """Offline verification of issuer tokens with a pinned operator-provided public key."""

    def __init__(self, key: str, issuer: str, audience: str, algorithm: str) -> None:
        if algorithm not in ("EdDSA", "RS256") or not (issuer and audience):
            raise ValueError("Configure JWT issuer, audience and a supported asymmetric algorithm")
        self.key = key
        self.issuer = issuer
        self.audience = audience
        self.algorithm = algorithm

    def authenticate(self, header: str) -> Subject | None:
        token = bearer(header)
        if token is None:
            return None
        try:
            payload = jwt.decode(
                token,
                self.key,
                algorithms=[self.algorithm],
                audience=self.audience,
                issuer=self.issuer,
                options={"require": ["exp", "sub", "aud", "iss"]},
            )
            return _subject.validate_python(payload["sub"])
        except (ValidationError, jwt.InvalidTokenError):
            return None


def customer_identity(demo: bool, path: Path | None) -> IdentityProvider:
    jwt_key = os.getenv("HARBOR_CUSTOMER_JWT_KEY_FILE")
    if jwt_key and not demo:
        return JwtIdentity(
            Path(jwt_key).read_text(encoding="utf-8"),
            os.getenv("HARBOR_CUSTOMER_JWT_ISSUER", ""),
            os.getenv("HARBOR_CUSTOMER_JWT_AUDIENCE", ""),
            os.getenv("HARBOR_CUSTOMER_JWT_ALGORITHM", "RS256"),
        )
    if demo:
        return StaticIdentity(
            {subject: digest(alias.encode()) for alias, subject in DEMO_TOKENS.items()}
        )
    document = credentials("gateway", path)
    if not document.customer_digests:
        raise ValueError("Secured gateway requires an identity provider configuration")
    return StaticIdentity(document.customer_digests)


def exclusive_write(path: Path, data: str) -> None:
    with os.fdopen(
        os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8"
    ) as file:
        file.write(data)


def generate_credentials(directory: Path) -> None:
    directory.mkdir(mode=0o700, parents=True)
    private = {link: Ed25519PrivateKey.generate() for link in LINKS}
    tokens = {alias: secrets.token_urlsafe(32) for alias in DEMO_TOKENS}
    ops = secrets.token_urlsafe(32)
    for role in SERVICES:
        outgoing = {
            link: key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()).decode()
            for link, key in private.items()
            if link.split(":")[0] == role
        }
        incoming = {
            link: key.public_key()
            .public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)
            .decode()
            for link, key in private.items()
            if link.split(":")[1] == role
        }
        config = Credentials(
            role=role,
            outgoing=outgoing,
            incoming=incoming,
            ops_digest=digest(ops.encode()),
            customer_digests={
                subject: digest(tokens[alias].encode()) for alias, subject in DEMO_TOKENS.items()
            }
            if role == "gateway"
            else {},
        )
        exclusive_write(directory / f"{role}.json", config.model_dump_json(indent=2) + "\n")
    exclusive_write(directory / "client.json", json.dumps(tokens) + "\n")
    exclusive_write(directory / "metrics.token", ops + "\n")
    ids = (10001, 10001)
    if sys.platform != "win32" and os.getuid() != 0:
        ids = (os.getuid(), os.getgid())
    exclusive_write(directory / "compose.env", f"HARBOR_UID={ids[0]}\nHARBOR_GID={ids[1]}\n")


def client_token(path: Path | None = None, alias: str = PRIMARY_ALIAS) -> str:
    if configured := os.getenv("FLAGSHIP_CLIENT_TOKEN"):
        return configured
    target = path or Path(".flagship/identity/client.json")
    if path is not None or target.exists():
        tokens = json.loads(target.read_text(encoding="utf-8"))
        if not isinstance(tokens, dict) or not isinstance(tokens.get(alias), str):
            raise ValueError("Expected a synthetic customer token in the client credential file")
        return cast(str, tokens[alias])
    return alias
