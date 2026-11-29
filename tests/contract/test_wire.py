import time

import httpx

from flagship.contracts import Balance, Work
from flagship.fixtures import PRIMARY_CUSTOMER
from flagship.observability import Telemetry
from flagship.protocols.a2a import A2AAgents
from flagship.security import LinkAuth
from tests.wire import services


async def test_real_a2a_to_mcp_balance() -> None:
    async with (
        services(roles=("mcp", "accounts")) as stack,
        httpx.AsyncClient(trust_env=False) as http,
    ):
        clients = A2AAgents(stack.settings, LinkAuth("gateway", True), http, Telemetry("test"))
        result = await clients.exchange(
            Work(skill="balance"),
            "accounts",
            PRIMARY_CUSTOMER,
            int(time.time() * 1000) + 3500,
            2,
        )
        assert result.error is None
        assert result.task_id and result.evidence
        assert isinstance(result.evidence.data, Balance)
        assert result.evidence.data.available_cents == 125430
