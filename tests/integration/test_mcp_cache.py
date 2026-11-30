import asyncio
import time

import httpx
import httpx2

from flagship.contracts import Balance, ToolFailure, Work
from flagship.fixtures import PRIMARY_CUSTOMER, SECONDARY_CUSTOMER
from flagship.mcp_server.app import ScopedServer
from flagship.observability import Telemetry
from flagship.protocols import mcp
from flagship.security import Claims, LinkAuth, generate_credentials
from flagship.settings import Settings
from tests.e2e.test_gateway import ask
from tests.wire import services


async def test_mcp_warm_invocation_is_one_request_and_catalog_is_role_scoped() -> None:
    async with (
        services() as stack,
        httpx.AsyncClient(
            base_url=stack.settings.urls["gateway"],
            trust_env=False,
        ) as http,
    ):
        series = stack.telemetry["mcp"].registry
        labels = {"operation": "mcp.rpc", "result": "200"}
        assert (await ask(http, "Show my balance")).status == "ok"
        assert series.get_sample_value("flagship_requests_total", labels) == 2
        assert (await ask(http, "Show my balance")).status == "ok"
        assert series.get_sample_value("flagship_requests_total", labels) == 3
        # The catalog depends on the agent role, so another customer reuses it.
        reply = await http.post(
            "/v1/ask",
            json={"prompt": "Show my balance"},
            headers={"authorization": "Bearer demo-jamie"},
        )
        assert reply.json()["results"][0]["evidence"]["data"]["available_cents"] == 70215
        assert series.get_sample_value("flagship_requests_total", labels) == 4
        # A foreign record miss names a record, so it must not invalidate the role catalog.
        foreign = await ask(http, "Show the balance for AC-2002")
        assert foreign.results[0].error == "not_available"
        assert series.get_sample_value("flagship_requests_total", labels) == 5
        assert (await ask(http, "Show my balance")).status == "ok"
        assert series.get_sample_value("flagship_requests_total", labels) == 6


async def test_cold_discovery_overlaps_and_keeps_customer_and_role_boundaries(
    tmp_path, monkeypatch
) -> None:
    directory = tmp_path / "identity"
    generate_credentials(directory)
    release_first = asyncio.Event()
    first_entered = asyncio.Event()
    original = ScopedServer.list_tools
    arrivals = 0

    async def list_tools(self):
        nonlocal arrivals
        definitions = await original(self)
        arrivals += 1
        if arrivals == 1:
            first_entered.set()
            await release_first.wait()
        return definitions

    monkeypatch.setattr(ScopedServer, "list_tools", list_tools)
    async with (
        services(Settings(credentials_path=directory), roles=("mcp",)) as stack,
        httpx2.AsyncClient(trust_env=False, event_hooks={"request": [mcp.attach_headers]}) as http,
    ):
        accounts = mcp.McpTools(
            stack.settings.urls["mcp"],
            "accounts",
            LinkAuth("accounts", False, directory),
            http,
            Telemetry("accounts"),
        )
        payments = mcp.McpTools(
            stack.settings.urls["mcp"],
            "payments",
            LinkAuth("payments", False, directory),
            http,
            Telemetry("payments"),
        )
        alex = Claims(
            subject=PRIMARY_CUSTOMER,
            caller="gateway",
            audience="accounts",
            deadline_ms=int(time.time() * 1000) + 5000,
        )
        jamie = alex.model_copy(update={"subject": SECONDARY_CUSTOMER})
        work = Work(skill="balance")

        async with asyncio.TaskGroup() as group:
            first = group.create_task(accounts.use(work, alex))
            try:
                await asyncio.wait_for(first_entered.wait(), timeout=3)
                same_role = await asyncio.wait_for(accounts.use(work, jamie), timeout=3)
                assert same_role.evidence and isinstance(same_role.evidence.data, Balance)
                assert same_role.evidence.data.account.account_id == "AC-2001"
                current = accounts.catalog
                assert current is not None
            finally:
                release_first.set()
        assert accounts.catalog is current
        own = first.result().evidence
        assert own and isinstance(own.data, Balance) and own.data.account.account_id == "AC-1001"

        async with accounts.session(jamie) as session:
            assert session.definitions is current[1]
            missing = await session.invoke("get_account_balance", {"account_id": "AC-1001"})
            assert missing == ToolFailure(error="not_available")
            assert await session.invoke("get_payment_status", {}) == ToolFailure(
                error="tool_unavailable"
            )
        assert accounts.catalog is current
        async with payments.session(jamie) as session:
            assert "get_payment_status" in session.definitions
            assert "get_account_balance" not in session.definitions


async def test_discovery_failure_expiry_and_invalidation_over_tcp(monkeypatch) -> None:
    original = ScopedServer.list_tools
    fail_listing = True

    async def list_tools(self):
        nonlocal fail_listing
        if fail_listing:
            fail_listing = False
            raise RuntimeError("Injected discovery failure")
        return await original(self)

    monkeypatch.setattr(ScopedServer, "list_tools", list_tools)
    async with (
        services(roles=("mcp",)) as stack,
        httpx2.AsyncClient(trust_env=False, event_hooks={"request": [mcp.attach_headers]}) as http,
    ):
        tools = mcp.McpTools(
            stack.settings.urls["mcp"],
            "accounts",
            LinkAuth("accounts", True),
            http,
            Telemetry("accounts"),
        )
        claims = Claims(
            subject=PRIMARY_CUSTOMER,
            caller="gateway",
            audience="accounts",
            deadline_ms=int(time.time() * 1000) + 5000,
        )
        work = Work(skill="balance")
        assert (await tools.use(work, claims)).error == "tool_unavailable"
        assert tools.catalog is None
        assert (await tools.use(work, claims)).evidence
        assert tools.catalog is not None
        first = tools.catalog[1]

        async def unavailable(self, name, arguments, context=None):
            return self.reject("tool_unavailable")

        with monkeypatch.context() as failure:
            failure.setattr(ScopedServer, "call_tool", unavailable)
            assert (await tools.use(work, claims)).error == "tool_unavailable"
            assert tools.catalog is None

        assert (await tools.use(work, claims)).evidence
        assert tools.catalog and tools.catalog[1] is not first
        current = tools.catalog[1]
        tools.invalidate(first)
        assert tools.catalog and tools.catalog[1] is current

        tools.catalog = (time.monotonic() - 1, current)
        fail_listing = True
        assert (await tools.use(work, claims)).error == "tool_unavailable"
        assert tools.catalog[1] is current
        assert (await tools.use(work, claims)).evidence
        assert tools.catalog[1] is not current
