"""Service factories and a local supervisor with real loopback HTTP listeners."""

import asyncio
import socket
from collections.abc import AsyncIterator, Iterable, Iterator
from contextlib import AsyncExitStack, asynccontextmanager, contextmanager
from urllib.parse import urlsplit

import uvicorn
from starlette.types import ASGIApp

from flagship.http import OperationalAccess
from flagship.observability import Telemetry
from flagship.security import Service, credentials
from flagship.settings import Settings

ROLES: tuple[Service, ...] = ("mcp", "accounts", "payments", "support", "gateway")


def service(role: Service, settings: Settings, telemetry: Telemetry) -> ASGIApp:
    app = build_service(role, settings, telemetry)
    if settings.mode == "secured":
        return OperationalAccess(app, credentials(role, settings.credentials_path).ops_digest)
    return app


def build_service(role: Service, settings: Settings, telemetry: Telemetry) -> ASGIApp:
    if role == "gateway":
        from flagship.orchestrator.app import create_gateway

        return create_gateway(settings, telemetry)
    if role == "mcp":
        from flagship.mcp_server.app import create_mcp

        return create_mcp(settings, telemetry)

    from flagship.agents.app import create_agent

    return create_agent(role, settings, telemetry)


def config(app: ASGIApp, host: str = "127.0.0.1", port: int = 0) -> uvicorn.Config:
    return uvicorn.Config(
        app,
        host=host,
        port=port,
        log_config=None,
        access_log=False,
        lifespan="on",
        timeout_graceful_shutdown=3,
        server_header=False,
        proxy_headers=False,
    )


class LocalServer(uvicorn.Server):
    @contextmanager
    def capture_signals(self) -> Iterator[None]:
        # The top-level asyncio runner owns Ctrl+C for all five listeners.
        yield


@asynccontextmanager
async def running(
    settings: Settings,
    *,
    roles: Iterable[Service] = ROLES,
    ephemeral: bool = False,
    telemetry: dict[Service, Telemetry] | None = None,
) -> AsyncIterator[Settings]:
    roles = tuple(roles)
    telemetry = telemetry or {role: Telemetry(role) for role in roles}
    async with AsyncExitStack() as resources:
        sockets: dict[str, socket.socket] = {}
        urls = settings.urls.copy()
        for role in settings.urls:
            if role not in roles and not ephemeral:
                continue
            origin = urlsplit(urls[role])
            if not ephemeral and (
                origin.scheme != "http" or origin.hostname not in {"localhost", "127.0.0.1"}
            ):
                raise ValueError(
                    "The local supervisor binds only loopback HTTP. Use 'serve' for custom hosts."
                )
            listener = resources.enter_context(socket.socket())
            listener.bind(("127.0.0.1", 0 if ephemeral else (origin.port or 80)))
            sockets[role] = listener
            if ephemeral:
                urls[role] = f"http://127.0.0.1:{listener.getsockname()[1]}"
        settings = settings.model_copy(update={"urls": urls})
        # Keep disabled service ports reserved until cleanup for deterministic failures.
        servers: list[LocalServer] = []
        tasks: list[asyncio.Task[None]] = []
        try:
            for role in roles:
                server = LocalServer(config(service(role, settings, telemetry[role])))
                servers.append(server)
                tasks.append(asyncio.create_task(server.serve(sockets=[sockets[role]])))
            async with asyncio.timeout(8):
                while not all(server.started for server in servers):
                    for task in tasks:
                        if task.done():
                            task.result()
                            raise RuntimeError("Service exited during startup")
                    await asyncio.sleep(0.01)
            yield settings
        finally:
            for server in servers:
                server.should_exit = True
            await asyncio.gather(*tasks)
