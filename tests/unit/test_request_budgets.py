import asyncio
import time

import httpx
import pytest
from google.protobuf.json_format import MessageToDict
from pydantic import ValidationError

from flagship.agents.app import make_card
from flagship.contracts import Ask, Balance, Evidence, Outcome, Work
from flagship.fixtures import PRIMARY_CUSTOMER
from flagship.model_providers import Offline
from flagship.observability import Telemetry
from flagship.orchestrator.engine import Orchestrator
from flagship.protocols.a2a import A2AAgents, TransientAgentError
from flagship.security import LinkAuth
from flagship.settings import RoutingPolicy, Settings


async def test_a2a_read_timeout_is_a_deadline() -> None:
    settings = Settings()
    card = make_card("accounts", settings.urls["accounts"])

    def peer(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return httpx.Response(200, json=MessageToDict(card))
        raise httpx.ReadTimeout("peer did not answer", request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(peer)) as http:
        agents = A2AAgents(settings, LinkAuth("gateway", True), http, Telemetry("test"))
        reply = await agents.exchange(
            Work(skill="balance"), "accounts", PRIMARY_CUSTOMER, int(time.time() * 1000) + 2000, 1
        )
    assert reply.error == "deadline_exceeded"


@pytest.mark.parametrize(
    "settings",
    [
        {"default_timeout_ms": 2000, "attempt_ms": 1800, "cancel_ms": 400},
        {"default_timeout_ms": 1600, "attempt_ms": 1500, "cancel_ms": 100, "retries": 2},
        {"attempt_ms": 100, "connect_ms": 250},
    ],
)
def test_invalid_budget_relationships(settings: dict[str, int]) -> None:
    with pytest.raises(ValidationError):
        RoutingPolicy.model_validate(settings)


async def test_failed_child_does_not_cancel_successful_sibling(monkeypatch) -> None:
    telemetry = Telemetry("test")
    async with httpx.AsyncClient(trust_env=False) as http:
        settings = Settings()
        agents = A2AAgents(settings, LinkAuth("gateway", True), http, telemetry)

        async def exchange(work, *args, **kwargs):
            if work.skill == "payment_limits":
                raise RuntimeError("private-exception-detail")
            await asyncio.sleep(0.03)
            evidence = Evidence(
                tool="get_account_balance",
                data=Balance.model_validate(
                    {
                        "account": {"account_id": "AC-1001", "kind": "checking", "currency": "USD"},
                        "available_cents": 1,
                    }
                ),
            )
            return Outcome(skill="balance", agent="accounts", evidence=evidence)

        monkeypatch.setattr(agents, "exchange", exchange)
        service = Orchestrator(settings.routing, Offline(), agents, telemetry)
        result = await service.ask(
            Ask(prompt="Show my balance and payment limits"), PRIMARY_CUSTOMER
        )
        assert result.status == "partial"
        assert result.results[0].evidence
        assert result.results[1].error == "agent_unavailable"
        assert "private-exception-detail" not in result.model_dump_json()

        task = asyncio.create_task(service.ask(Ask(prompt="Show my balance"), PRIMARY_CUSTOMER))
        await asyncio.sleep(0)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task


async def test_retry_skips_sleep_when_the_failed_attempt_consumed_its_budget(monkeypatch) -> None:
    class ShortBudget:
        deadline_ms = 123
        readings = iter((0.5, 0.01))

        def remaining(self) -> float:
            return next(self.readings)

    telemetry = Telemetry("test")
    settings = Settings()
    async with httpx.AsyncClient(trust_env=False) as http:
        agents = A2AAgents(settings, LinkAuth("gateway", True), http, telemetry)

        async def unavailable(*args, **kwargs):
            raise TransientAgentError

        monkeypatch.setattr(agents, "exchange", unavailable)
        monkeypatch.setattr(
            "flagship.orchestrator.engine.random.uniform", lambda *args: pytest.fail("Stale sleep")
        )
        result = await Orchestrator(settings.routing, Offline(), agents, telemetry).delegate(
            Work(skill="balance"),
            PRIMARY_CUSTOMER,
            ShortBudget(),
        )
    assert result.error == "deadline_exceeded" and result.attempts == 1


async def test_outer_deadline_keeps_attempt_and_task_accounting(monkeypatch) -> None:
    telemetry = Telemetry("test")
    async with httpx.AsyncClient(trust_env=False) as http:
        settings = Settings()
        agents = A2AAgents(settings, LinkAuth("gateway", True), http, telemetry)

        async def exchange(work, *args, on_task=None):
            # The agent accepts the task, then the branch outlives the outer deadline,
            # as a starved event loop can make it do.
            on_task("task-accepted")
            await asyncio.sleep(5)

        monkeypatch.setattr(agents, "exchange", exchange)
        service = Orchestrator(settings.routing, Offline(), agents, telemetry)
        result = await service.ask(Ask(prompt="Show my balance", timeout_ms=300), PRIMARY_CUSTOMER)
    outcome = result.results[0]
    assert outcome.error == "deadline_exceeded"
    assert (outcome.attempts, outcome.task_id) == (1, "task-accepted")
