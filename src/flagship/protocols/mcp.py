"""Scoped MCP SDK sessions and schema validation on the consuming side."""

import asyncio
from contextvars import ContextVar
from typing import Any

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.exceptions import MCPError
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
from flagship.security import Claims, LinkAuth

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

# A ContextVar carries the token into the SDK transport task without mutating the pool's defaults.
_wire_headers: ContextVar[dict[str, str]] = ContextVar("mcp_wire_headers")


async def attach_headers(request: httpx2.Request) -> None:
    # Do not send stale context if this client is used accidentally outside a scoped session.
    request.headers.update(_wire_headers.get())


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

    async def use(self, work: Work, identity: Claims) -> Outcome:
        skill = work.skill
        capability = CAPABILITIES[skill]
        if capability.domain != self.domain:
            return Outcome(skill=skill, agent=self.domain, error="invalid_arguments")
        if skill == "payment_status" and work.payment_id is None:
            return Outcome(skill=skill, agent=self.domain, error="invalid_arguments")
        tool = capability.tool
        with self.telemetry.span("mcp.client", {"mcp.tool": tool}):
            claims = Claims(
                subject=identity.subject,
                caller=self.domain,
                audience="mcp",
                deadline_ms=identity.deadline_ms,
            )
            headers = {**outgoing_headers(), "authorization": f"Bearer {self.auth.sign(claims)}"}
            pointer = _wire_headers.set(headers)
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
                    listing = await client.list_tools()
                    if tool not in {item.name for item in listing.tools}:
                        return Outcome(skill=skill, agent=self.domain, error="tool_unavailable")
                    reply = await client.call_tool(tool, tool_args(work))
                    payload: dict[str, Any] = reply.structured_content or {}
                    if reply.is_error:
                        error = payload.get("error")
                        if error in ("not_available", "invalid_arguments"):
                            failure = ToolFailure.model_validate(payload)
                            return Outcome(skill=skill, agent=self.domain, error=failure.error)
                        return Outcome(skill=skill, agent=self.domain, error="tool_unavailable")
                    # The SDK wraps union return schemas with a top-level result property.
                    if set(payload) == {"result"} and isinstance(payload["result"], dict):
                        payload = payload["result"]
                    if "error" in payload:
                        failure = ToolFailure.model_validate(payload)
                        return Outcome(skill=skill, agent=self.domain, error=failure.error)
                    data = RESULTS[tool].model_validate(payload, strict=True)
                    if isinstance(data, Transactions) and skill == "spending":
                        totals: dict[str, int] = {}
                        for transaction in data.transactions:
                            if transaction.amount_cents < 0:
                                category = transaction.category
                                totals[category] = (
                                    totals.get(category, 0) - transaction.amount_cents
                                )
                        return Outcome(
                            skill=skill,
                            agent=self.domain,
                            evidence=Evidence(
                                tool=tool,
                                data=Spending(
                                    account=data.account,
                                    category_cents=totals,
                                    transactions_considered=len(data.transactions),
                                ),
                            ),
                        )
                    return Outcome(
                        skill=skill, agent=self.domain, evidence=Evidence(tool=tool, data=data)
                    )
            except TimeoutError:
                self.telemetry.timeouts.labels("mcp_client").inc()
                return Outcome(skill=skill, agent=self.domain, error="deadline_exceeded")
            except (MCPError, OSError, httpx2.HTTPError, ExceptionGroup, ValidationError):
                return Outcome(skill=skill, agent=self.domain, error="tool_unavailable")
            finally:
                _wire_headers.reset(pointer)
