"""Scoped MCP sessions, role-safe discovery cache and typed tool results."""

import asyncio
import time
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import asynccontextmanager
from contextvars import ContextVar
from typing import Any

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.exceptions import MCPError
from mcp.types import CallToolRequest, CallToolRequestParams, CallToolResult, Tool
from pydantic import ValidationError

from flagship.catalog import CAPABILITIES, tool_args
from flagship.contracts import (
    Accounts,
    Balance,
    Documents,
    Domain,
    Evidence,
    Outcome,
    Payment,
    PaymentLimits,
    Spending,
    ToolFailure,
    Transactions,
    Work,
)
from flagship.observability import Telemetry, outgoing_headers
from flagship.security import Binding, Claims, LinkAuth, outbound

VERSION = "2026-07-28"
RESULTS: dict[
    str, type[Accounts | Balance | Documents | Payment | PaymentLimits | Transactions]
] = {
    "get_customer_accounts": Accounts,
    "get_account_balance": Balance,
    "get_recent_transactions": Transactions,
    "get_payment_status": Payment,
    "get_payment_limits": PaymentLimits,
    "search_product_information": Documents,
    "search_support_policies": Documents,
}
CACHE_SECONDS = 30
_wire_headers: ContextVar[dict[str, str]] = ContextVar("mcp_wire_headers")


async def attach_headers(request: httpx2.Request) -> None:
    request.headers.update(_wire_headers.get())
    if link := outbound.get():
        auth, claims = link
        binding = Binding.http(request.method, request.url.path, request.content)
        request.headers["authorization"] = f"Bearer {auth.sign(claims, binding)}"


class ToolSession:
    def __init__(
        self,
        client: Client,
        definitions: dict[str, Tool],
        invalidate: Callable[[dict[str, Tool]], None],
        telemetry: Telemetry,
    ) -> None:
        self.client = client
        self.definitions = definitions
        self.invalidate = invalidate
        self.telemetry = telemetry

    async def invoke(self, name: str, arguments: Mapping[str, Any]) -> Evidence | ToolFailure:
        if name not in self.definitions:
            return ToolFailure(error="tool_unavailable")
        with self.telemetry.span("mcp.invoke", {"mcp.tool": name}):
            # Use the SDK's typed call with our own result validation. The high-level helper
            # would implicitly list tools when a new stateless session has an empty schema cache.
            reply = await self.client.session.send_request(
                CallToolRequest(params=CallToolRequestParams(name=name, arguments=dict(arguments))),
                CallToolResult,
            )
            payload = reply.structured_content or {}
            if reply.is_error:
                failure = ToolFailure.model_validate(payload)
                # not_available also represents record misses. Keep the catalog and let
                # the server reject stale permissions on each invocation until TTL refresh.
                if failure.error == "tool_unavailable":
                    self.invalidate(self.definitions)
                self.telemetry.failure(failure.error)
                return failure
            return Evidence(tool=name, data=RESULTS[name].model_validate(payload, strict=True))


class McpTools:
    def __init__(
        self,
        url: str,
        domain: Domain,
        auth: LinkAuth,
        http: httpx2.AsyncClient,
        telemetry: Telemetry,
    ) -> None:
        self.url = f"{url}/mcp"
        self.domain = domain
        self.auth = auth
        self.http = http
        self.telemetry = telemetry
        self.allowed = {item.tool for item in CAPABILITIES.values() if item.domain == domain}
        # The server filters tools/list by the calling agent's role, not by customer, so one
        # catalog per role is exact. The server still authorizes every call, so a stale entry
        # can only produce a rejected call, never broader access.
        self.catalog: tuple[float, dict[str, Tool]] | None = None

    def invalidate(self, definitions: dict[str, Tool]) -> None:
        if self.catalog is not None and self.catalog[1] is definitions:
            self.catalog = None

    async def discover(self, client: Client) -> dict[str, Tool]:
        cached = self.catalog
        if cached and cached[0] > time.monotonic():
            return cached[1]
        # Concurrent misses list on their own authenticated sessions and deadlines.
        listing = await client.list_tools()
        tools = {item.name: item for item in listing.tools if item.name in self.allowed}
        # A slower request must not overwrite a newer catalog or undo an invalidation.
        if self.catalog is cached:
            self.catalog = (time.monotonic() + CACHE_SECONDS, tools)
        return tools

    @asynccontextmanager
    async def session(self, identity: Claims) -> AsyncIterator[ToolSession]:
        claims = Claims(
            subject=identity.subject,
            caller=self.domain,
            audience="mcp",
            deadline_ms=identity.deadline_ms,
        )
        with self.telemetry.span("mcp.client"):
            pointer = _wire_headers.set(outgoing_headers())
            proof = outbound.set((self.auth, claims))
            try:
                async with (
                    asyncio.timeout(identity.remaining()),
                    Client(
                        streamable_http_client(self.url, http_client=self.http),
                        mode=VERSION,
                        cache=None,
                        input_required_max_rounds=0,
                    ) as client,
                ):
                    tools = await self.discover(client)
                    yield ToolSession(client, tools, self.invalidate, self.telemetry)
            finally:
                outbound.reset(proof)
                _wire_headers.reset(pointer)

    async def use(self, work: Work, identity: Claims) -> Outcome:
        skill = work.skill
        capability = CAPABILITIES[skill]
        if (
            capability.domain != self.domain
            or skill == "payment_status"
            and work.payment_id is None
        ):
            return Outcome(skill=skill, agent=self.domain, error="invalid_arguments")
        try:
            async with self.session(identity) as session:
                result = await session.invoke(capability.tool, tool_args(work))
        except TimeoutError as error:
            self.telemetry.timeouts.labels("mcp_client").inc()
            self.telemetry.failure("deadline_exceeded", error)
            return Outcome(skill=skill, agent=self.domain, error="deadline_exceeded")
        except (MCPError, OSError, httpx2.HTTPError, ExceptionGroup, ValidationError) as error:
            self.telemetry.failure("tool_unavailable", error)
            return Outcome(skill=skill, agent=self.domain, error="tool_unavailable")
        if isinstance(result, ToolFailure):
            return Outcome(skill=skill, agent=self.domain, error=result.error)
        if isinstance(result.data, Transactions) and skill == "spending":
            result = spending(result)
        return Outcome(skill=skill, agent=self.domain, evidence=result)


def spending(evidence: Evidence) -> Evidence:
    data = evidence.data
    if not isinstance(data, Transactions):
        raise ValueError("Expected transactions for a spending summary")
    totals: dict[str, int] = {}
    for item in data.transactions:
        if item.amount_cents < 0:
            totals[item.category] = totals.get(item.category, 0) - item.amount_cents
    return Evidence(
        tool=evidence.tool,
        data=Spending(
            account=data.account,
            category_cents=totals,
            transactions_considered=len(data.transactions),
        ),
    )
