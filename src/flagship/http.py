"""ASGI boundaries for link authentication, admission, and local fault profiles."""

import asyncio
from collections.abc import AsyncIterator, Iterable
from contextlib import asynccontextmanager
from typing import Literal

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from flagship.contracts import Domain
from flagship.observability import Telemetry
from flagship.security import LinkAuth, identity
from flagship.settings import Settings


class BodyLimit:
    def __init__(self, app: ASGIApp, path: str) -> None:
        self.app = app
        self.path = path

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] != self.path or scope["method"] != "POST":
            await self.app(scope, receive, send)
            return
        body = bytearray()
        try:
            async with asyncio.timeout(3):
                while True:
                    incoming = await receive()
                    if incoming["type"] == "http.disconnect":
                        return
                    chunk = incoming.get("body", b"")
                    if len(body) + len(chunk) > 16000:
                        await JSONResponse({"error": "request_too_large"}, 413)(
                            scope,
                            receive,
                            send,
                        )
                        return
                    body.extend(chunk)
                    if not incoming.get("more_body", False):
                        break
        except TimeoutError:
            await JSONResponse({"error": "request_body_timeout"}, 408)(scope, receive, send)
            return

        delivered = False

        async def bounded_receive() -> Message:
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        await self.app(scope, bounded_receive, send)


class LinkBoundary:
    def __init__(
        self,
        app: ASGIApp,
        auth: LinkAuth,
        audience: Domain | Literal["mcp"],
        path: str,
        hosts: Iterable[str],
        settings: Settings,
        telemetry: Telemetry,
    ) -> None:
        self.app = app
        self.auth = auth
        self.audience = audience
        self.path = path
        self.hosts = set(hosts)
        self.settings = settings
        self.telemetry = telemetry
        self.remaining = settings.routing.concurrency * settings.routing.parallel
        self.injected = False

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] != self.path:
            await self.app(scope, receive, send)
            return
        request_headers = Headers(scope=scope)
        if request_headers.get("origin") or request_headers.get("host") not in self.hosts:
            await JSONResponse({"error": "origin_or_host_rejected"}, 403)(scope, receive, send)
            return
        claims = self.auth.verify(request_headers.get("authorization", ""), self.audience)
        if claims is None:
            self.telemetry.event("link_denied", reason="invalid_credentials")
            await JSONResponse({"error": "invalid_credentials"}, 401)(scope, receive, send)
            return
        if self.remaining <= 0:
            await JSONResponse({"error": "overloaded"}, 503)(scope, receive, send)
            return
        pointer = identity.set(claims)
        self.remaining -= 1
        try:
            if self.settings.faults and self.settings.fault_target == self.audience:
                kind = self.settings.fault_kind
                if kind == "unavailable" or (kind == "fail_once" and not self.injected):
                    self.injected = True
                    await JSONResponse({"error": "injected_unavailability"}, 503)(
                        scope,
                        receive,
                        send,
                    )
                    return
            await self.app(scope, receive, send)
        finally:
            self.remaining += 1
            identity.reset(pointer)


@asynccontextmanager
async def close_telemetry(telemetry: Telemetry) -> AsyncIterator[None]:
    try:
        yield
    finally:
        await asyncio.to_thread(telemetry.provider.shutdown)
