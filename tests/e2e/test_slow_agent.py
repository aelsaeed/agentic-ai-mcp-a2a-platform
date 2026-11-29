import httpx
import pytest

from flagship.settings import RoutingPolicy, Settings
from tests.e2e.test_gateway import ask
from tests.wire import services


@pytest.mark.parametrize("attempt_ms,expected_status", [(6000, "ok"), (1000, "failed")])
async def test_wire_attempt_budget_controls_a_slow_agent(
    attempt_ms: int, expected_status: str
) -> None:
    settings = Settings(
        mode="demo",
        faults=True,
        fault_target="accounts",
        fault_kind="delay",
        fault_delay_ms=2000,
        routing=RoutingPolicy(default_timeout_ms=7000, attempt_ms=attempt_ms, retries=0),
    )
    async with (
        services(settings) as live,
        httpx.AsyncClient(
            base_url=live.settings.urls["gateway"],
            trust_env=False,
            timeout=8,
        ) as http,
    ):
        answer = await ask(http, "Show my balance")
    assert answer.status == expected_status
    if expected_status == "failed":
        assert answer.results[0].error == "deadline_exceeded"
