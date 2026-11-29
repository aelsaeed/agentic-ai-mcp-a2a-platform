"""FastAPI ingress, bounded admission, and cancellation on client disconnect."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from typing import Annotated

import httpx
from a2a.utils.errors import A2AError
from fastapi import FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp

from flagship.contracts import Answer, Ask
from flagship.http import BodyLimit, close_telemetry
from flagship.model_providers import model_provider
from flagship.observability import Observe, Telemetry, correlation, trace_id
from flagship.orchestrator.engine import Orchestrator
from flagship.protocols.a2a import A2AAgents
from flagship.security import LinkAuth, customer_identity
from flagship.settings import Settings


def create_gateway(settings: Settings, telemetry: Telemetry) -> ASGIApp:
    customer_auth = customer_identity(settings.mode == "demo", settings.credentials_path)
    link_auth = LinkAuth("gateway", settings.mode == "demo", settings.credentials_path)
    slots = settings.routing.concurrency
    engine: Orchestrator
    pooled = httpx.AsyncClient(
        trust_env=False,
        follow_redirects=False,
        timeout=httpx.Timeout(None, connect=settings.routing.connect_ms / 1000),
        limits=httpx.Limits(max_connections=slots * settings.routing.parallel + 4),
    )
    agents = A2AAgents(settings, link_auth, pooled, telemetry)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        nonlocal engine
        async with close_telemetry(telemetry), pooled, model_provider(settings, telemetry) as model:
            engine = Orchestrator(
                settings.routing,
                model,
                agents,
                telemetry,
                reason_accounts=settings.model_mode == "openai",
            )
            yield

    app = FastAPI(
        title="Harbor synthetic financial assistant",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.router.routes.extend(telemetry.routes())

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, error: RequestValidationError) -> JSONResponse:
        return JSONResponse({"error": "invalid_request", "correlation_id": correlation.get()}, 422)

    @app.get("/readyz", include_in_schema=False)
    async def ready() -> JSONResponse:
        async def check(domain: str) -> tuple[str, bool]:
            try:
                report = await pooled.get(f"{settings.urls[domain]}/readyz", timeout=0.6)
                return domain, report.is_success
            except (httpx.HTTPError, A2AError, ValueError):
                return domain, False

        states = dict(
            await asyncio.gather(*(check(domain) for domain in settings.routing.enabled_domains))
        )
        ok = bool(states) and all(states.values())
        return JSONResponse(
            {"status": "ready" if ok else "not_ready", "agents": states}, 200 if ok else 503
        )

    @app.get("/v1/config")
    async def config() -> dict[str, str]:
        return {"model_mode": settings.model_mode}

    @app.post("/v1/ask", response_model=Answer)
    async def ask(
        body: Ask,
        request: Request,
        authorization: Annotated[str, Header()] = "",
    ) -> Answer | JSONResponse:
        nonlocal slots
        subject = customer_auth.authenticate(authorization)
        identifiers = {"correlation_id": correlation.get(), "trace_id": trace_id()}
        if subject is None:
            return JSONResponse(
                {"error": "invalid_credentials", **identifiers},
                401,
                headers={"WWW-Authenticate": "Bearer"},
            )
        if slots <= 0:
            return JSONResponse({"error": "overloaded", **identifiers}, 503)
        slots -= 1
        try:

            async def disconnect() -> None:
                while (await request.receive())["type"] != "http.disconnect":
                    pass

            work = asyncio.create_task(engine.ask(body, subject))
            monitor = asyncio.create_task(disconnect())
            try:
                done, _ = await asyncio.wait({work, monitor}, return_when=asyncio.FIRST_COMPLETED)
                if work in done:
                    return work.result()
                return JSONResponse({"error": "client_disconnected", **identifiers}, 499)
            finally:
                monitor.cancel()
                work.cancel()
                with suppress(asyncio.CancelledError):
                    await monitor
                with suppress(asyncio.CancelledError):
                    await work
        finally:
            slots += 1

    return Observe(BodyLimit(app, "/v1/ask"), telemetry, {"/v1/ask": "gateway.ask"})
