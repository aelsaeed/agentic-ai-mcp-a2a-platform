import pytest
from httpx import AsyncClient

from flagship.contracts import Answer
from flagship.runtime import ROLES
from flagship.settings import RoutingPolicy, Settings
from tests.wire import services

HEADERS = {"authorization": "Bearer demo-alex"}


async def ask(http: AsyncClient, prompt: str, timeout_ms: int | None = None) -> Answer:
    result = await http.post(
        "/v1/ask", headers=HEADERS, json={"prompt": prompt, "timeout_ms": timeout_ms}
    )
    assert result.status_code == 200, result.text
    return Answer.model_validate(result.json())


async def test_real_gateway_fans_out_and_aggregates() -> None:
    async with (
        services() as stack,
        AsyncClient(base_url=stack.settings.urls["gateway"], trust_env=False) as http,
    ):
        result = await ask(http, "My balance and status of PM-1001 and card replacement policy")
        assert result.status == "ok"
        assert [item.agent for item in result.results] == ["accounts", "payments", "support"]
        assert len({item.task_id for item in result.results}) == 3
        assert result.results[0].evidence.data.available_cents == 125430
        assert result.results[1].evidence.data.status == "pending"
        assert result.results[2].evidence.data.documents[0].document_id == "pol-card"
        assert len(result.trace_id) == len(result.correlation_id) == 32
        assert (await http.get("/readyz")).status_code == 200


async def test_partial_and_no_agent() -> None:
    roles = [role for role in ROLES if role != "payments"]
    async with (
        services(roles=roles) as stack,
        AsyncClient(base_url=stack.settings.urls["gateway"], trust_env=False) as http,
    ):
        answer = await ask(http, "balance and payment limits")
        assert answer.status == "partial"
        assert [(item.error, item.attempts) for item in answer.results] == [
            (None, 1),
            ("agent_unavailable", 2),
        ]
        assert (await http.get("/readyz")).status_code == 503


@pytest.mark.parametrize(
    "target,kind,expected,attempts",
    [
        ("accounts", "fail_once", None, 2),
        ("accounts", "delay", "deadline_exceeded", 1),
        ("mcp", "unavailable", "tool_unavailable", 1),
    ],
)
async def test_injected_faults_are_bounded(target, kind, expected, attempts) -> None:
    settings = Settings(
        faults=True,
        mode="demo",
        fault_target=target,
        fault_kind=kind,
        fault_delay_ms=1800 if kind == "delay" else 0,
        routing=RoutingPolicy(attempt_ms=450),
    )
    async with (
        services(settings) as stack,
        AsyncClient(base_url=stack.settings.urls["gateway"], trust_env=False) as http,
    ):
        answer = await ask(http, "Show my balance")
        assert len(answer.results) == 1
        assert (answer.results[0].error, answer.results[0].attempts) == (expected, attempts)
