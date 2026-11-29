"""MCP 2026-07-28 Streamable HTTP service backed by synthetic SQLite."""

import asyncio
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any
from urllib.parse import urlsplit

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError, UnexpectedToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import CallToolResult, InputRequiredResult, TextContent, Tool, ToolAnnotations
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route
from starlette.types import ASGIApp

from flagship.contracts import (
    AccountId,
    Accounts,
    Balance,
    Contract,
    Documents,
    Limit,
    Payment,
    PaymentId,
    PaymentLimits,
    ToolErrorCode,
    ToolFailure,
    Topic,
    Transactions,
)
from flagship.http import BodyLimit, LinkBoundary, close_telemetry
from flagship.mcp_server.store import Store
from flagship.observability import Observe, Telemetry, request_context
from flagship.security import LinkAuth, Subject, identity
from flagship.settings import Settings

TOOLS: dict[str, frozenset[str]] = {
    "accounts": frozenset(
        {"get_customer_accounts", "get_account_balance", "get_recent_transactions"}
    ),
    "payments": frozenset({"get_payment_status", "get_payment_limits", "search_support_policies"}),
    "support": frozenset({"search_product_information", "search_support_policies"}),
}


READ_ONLY = ToolAnnotations(read_only_hint=True, idempotent_hint=True, open_world_hint=False)


class RejectedTool(ToolError):
    def __init__(self, code: ToolErrorCode) -> None:
        super().__init__(code)
        self.code = code


class ScopedServer(MCPServer[None]):
    def __init__(self, telemetry: Telemetry) -> None:
        super().__init__("Harbor synthetic data", version="0.1.0")
        self.telemetry = telemetry

    async def list_tools(self) -> list[Tool]:
        claims = identity.get(None)
        if claims is None:
            return []
        visible = TOOLS.get(claims.caller, ())
        return [
            tool.model_copy(
                update={
                    "input_schema": {**tool.input_schema, "additionalProperties": False},
                }
            )
            for tool in await super().list_tools()
            if tool.name in visible
        ]

    def reject(
        self,
        error: ToolErrorCode,
    ) -> CallToolResult:
        self.telemetry.event("mcp_tool_rejected", result=error)
        return CallToolResult(
            is_error=True,
            content=[TextContent(type="text", text=error)],
            structured_content={"error": error},
        )

    async def call_tool(
        self,
        name: str,
        arguments: dict[str, Any],
        context: Context[None, Any] | None = None,
    ) -> CallToolResult | InputRequiredResult:
        schema = next(
            (tool.input_schema for tool in await self.list_tools() if tool.name == name), None
        )
        if schema is None:
            return self.reject("not_available")
        if arguments.keys() - schema.get("properties", {}).keys():
            return self.reject("invalid_arguments")
        try:
            return await super().call_tool(name, arguments, context)
        except UnexpectedToolError as error:
            cause = error.__cause__
            self.telemetry.failure(
                "tool_unavailable", cause if isinstance(cause, Exception) else error
            )
            return self.reject("tool_unavailable")
        except ToolError as error:
            # The SDK wraps tool-body errors with the original exception as its cause.
            cause = error.__cause__
            return self.reject(
                cause.code if isinstance(cause, RejectedTool) else "invalid_arguments"
            )


def create_mcp(settings: Settings, telemetry: Telemetry) -> ASGIApp:
    server = ScopedServer(telemetry)
    auth = LinkAuth("mcp", settings.mode == "demo", settings.credentials_path)
    store: Store

    async def use[T: Contract](tool: str, read: Callable[[Subject], T | ToolFailure]) -> T:
        claims = identity.get(None)
        result = "denied"
        start = time.monotonic()
        with telemetry.span(
            f"tool.{tool}", {"mcp.tool": tool}, parent=request_context.get()
        ) as span:
            try:
                if claims is None or tool not in TOOLS.get(claims.caller, ()):
                    raise RejectedTool("not_available")
                budget = claims.remaining()
                if budget <= 0:
                    result = "deadline_exceeded"
                    raise RejectedTool("deadline_exceeded")
                if settings.fault_target == "mcp" and settings.fault_kind == "delay":
                    await asyncio.sleep(min(settings.fault_delay_ms / 1000, budget))
                    if claims.remaining() <= 0:
                        result = "deadline_exceeded"
                        raise RejectedTool("deadline_exceeded")

                def timed_read() -> T | ToolFailure:
                    began = time.monotonic()
                    try:
                        return read(claims.subject)
                    finally:
                        telemetry.sqlite.labels(tool).observe(time.monotonic() - began)

                data = await asyncio.to_thread(timed_read)
                if isinstance(data, ToolFailure):
                    result = data.error
                    raise RejectedTool(data.error)
                result = "ok"
                return data
            finally:
                span.set_attribute("flagship.result", result)
                if result != "ok":
                    telemetry.failure(result)
                telemetry.tool.labels(tool, result).observe(time.monotonic() - start)
                telemetry.event("mcp_tool", tool=tool, result=result)

    @server.tool(annotations=READ_ONLY)
    async def get_customer_accounts() -> Accounts:
        """List synthetic accounts owned by the authenticated customer."""
        return await use("get_customer_accounts", store.accounts)

    @server.tool(annotations=READ_ONLY)
    async def get_account_balance(account_id: AccountId | None = None) -> Balance:
        """Read an owned account's available balance, defaulting to checking."""
        return await use("get_account_balance", lambda sub: store.balance(sub, account_id))

    @server.tool(annotations=READ_ONLY)
    async def get_recent_transactions(
        account_id: AccountId | None = None,
        limit: Limit = 5,
    ) -> Transactions:
        """Read up to twenty transactions from an owned account."""
        return await use(
            "get_recent_transactions", lambda sub: store.transactions(sub, account_id, limit)
        )

    @server.tool(annotations=READ_ONLY)
    async def get_payment_status(payment_id: PaymentId) -> Payment:
        """Read an owned payment's status without changing it."""
        return await use("get_payment_status", lambda sub: store.payment(sub, payment_id))

    @server.tool(annotations=READ_ONLY)
    async def get_payment_limits() -> PaymentLimits:
        """Read limits for the authenticated synthetic customer."""
        return await use("get_payment_limits", store.limits)

    @server.tool(annotations=READ_ONLY)
    async def search_product_information(topic: Topic) -> Documents:
        """Read published fictional product documents for a fixed topic."""
        return await use("search_product_information", lambda _: store.documents("product", topic))

    @server.tool(annotations=READ_ONLY)
    async def search_support_policies(topic: Topic) -> Documents:
        """Read support or payment policy according to the authenticated agent role."""
        collection = "payments" if identity.get().caller == "payments" else "support"
        return await use("search_support_policies", lambda _: store.documents(collection, topic))

    async def ready(request: Request) -> Response:
        ok = await asyncio.to_thread(store.ready)
        return JSONResponse({"status": "ready" if ok else "not_ready"}, 200 if ok else 503)

    host = urlsplit(settings.urls["mcp"]).netloc
    wire = server.streamable_http_app(
        json_response=True,
        stateless_http=True,
        max_request_body_size=16000,
        transport_security=TransportSecuritySettings(allowed_hosts=[host]),
    )

    @asynccontextmanager
    async def lifespan(app: Starlette) -> AsyncIterator[None]:
        nonlocal store
        store = Store()
        async with close_telemetry(telemetry):
            try:
                async with wire.router.lifespan_context(wire):
                    yield
            finally:
                store.db.close()

    app = Starlette(
        routes=[*telemetry.routes(), Route("/readyz", ready), *wire.routes],
        lifespan=lifespan,
    )
    observed = Observe(app, telemetry, {"/mcp": "mcp.rpc"})
    return BodyLimit(
        LinkBoundary(observed, auth, "mcp", "/mcp", [host], settings, telemetry), "/mcp"
    )
