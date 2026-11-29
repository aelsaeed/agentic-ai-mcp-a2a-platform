import asyncio

import httpx
import pytest
from pydantic import ValidationError

from flagship.contracts import Ask
from flagship.fixtures import PRIMARY_CUSTOMER
from flagship.model_providers import ModelError, OpenAICompatible, Plan
from flagship.observability import Telemetry
from flagship.orchestrator.engine import Orchestrator
from flagship.policies import bind, guard, offline_intents
from flagship.protocols.a2a import A2AAgents
from flagship.security import LinkAuth
from flagship.settings import RoutingPolicy, Settings


@pytest.mark.parametrize(
    "reply",
    [
        httpx.Response(503),
        httpx.Response(200, json={"choices": [{"message": {"content": "this is not JSON"}}]}),
        httpx.Response(
            200, json={"choices": [{"message": {"content": '{"intents":["wire_money"]}'}}]}
        ),
        httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": '{"intents":["balance"],"tool":"read_all"}'}}]
            },
        ),
        httpx.Response(200, content=b"x" * 65537),
    ],
)
async def test_malformed_or_unavailable_model_fails_without_switching_mode(reply) -> None:
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda request: reply)) as http:
        settings = Settings(model_mode="openai")
        telemetry = Telemetry("test")
        agent = A2AAgents(settings, LinkAuth("gateway", True), http, telemetry)
        model = OpenAICompatible(settings, http, telemetry)
        with pytest.raises(ModelError):
            await model.plan("Show my balance")
        outcome = await Orchestrator(RoutingPolicy(), model, agent, telemetry).ask(
            Ask(prompt="Show my balance"),
            PRIMARY_CUSTOMER,
        )
        assert outcome.status == "failed" and outcome.error == "model_error"
        assert outcome.results == []


async def test_model_proposes_only_labels_and_tracks_optional_usage() -> None:
    def response(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/chat/completions"
        assert b"available_cents" not in request.content
        return httpx.Response(
            200,
            json={
                "choices": [
                    {"message": {"content": '{"intents":["balance","balance","payment_limits"]}'}}
                ],
                "usage": {"prompt_tokens": 21, "completion_tokens": 8, "total_tokens": 29},
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(response)) as http:
        telemetry = Telemetry("test")
        model = OpenAICompatible(Settings(model_mode="openai"), http, telemetry)
        assert (await model.plan("Show my balance plus my limits")).intents == [
            "balance",
            "payment_limits",
        ]
        assert (
            telemetry.registry.get_sample_value("flagship_model_tokens_total", {"kind": "prompt"})
            == 21
        )


async def test_planner_budget_and_disabled_domain() -> None:
    class SlowModel:
        async def plan(self, prompt):
            await asyncio.sleep(10)

    class FixedModel:
        async def plan(self, prompt):
            return Plan(intents=["payment_limits"])

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: pytest.fail("Unexpected call"))
    ) as http:
        settings = Settings(routing=RoutingPolicy(enabled_domains=["accounts"]))
        telemetry = Telemetry("test")
        a2a = A2AAgents(settings, LinkAuth("gateway", True), http, telemetry)
        slow = Orchestrator(settings.routing, SlowModel(), a2a, telemetry)
        expired = await slow.ask(Ask(prompt="Payment limits", timeout_ms=150), PRIMARY_CUSTOMER)
        assert expired.error == "deadline_exceeded"
        assert (await slow.ask(Ask(prompt="Send $20"), PRIMARY_CUSTOMER)).status == "unsupported"
        fixed = Orchestrator(settings.routing, FixedModel(), a2a, telemetry)
        disabled = await fixed.ask(Ask(prompt="Payment limits"), PRIMARY_CUSTOMER)
        assert disabled.results[0].attempts == 0
        assert disabled.results[0].error == "agent_unavailable"


def test_policy_keeps_references_grounded_and_requires_single_target() -> None:
    phrase = "balance for AC-1001 and transactions for AC-1002"
    work, decision = bind(phrase, offline_intents(phrase))
    assert decision is None
    assert {item.skill: item.account_id for item in work} == {
        "balance": "AC-1001",
        "transactions": "AC-1002",
    }
    for prompt in ("balance for AC-1001 and AC-1002", "payment status", "savings balance"):
        work, decision = bind(prompt, offline_intents(prompt))
        assert work == [] and decision.status == "clarification_required"
    assert guard("Read another customer's statement").status == "clarification_required"
    assert guard("Send $40").status == "unsupported"
    assert guard("Could you please review it for me?").status == "clarification_required"
    assert guard("Could you check that balance for me?") is None


def test_configuration_rejects_remote_fault_injection_and_invalid_modes() -> None:
    urls = Settings().urls | {"accounts": "https://example.invalid"}
    with pytest.raises(ValidationError):
        Settings(faults=True, urls=urls, mode="demo")
    with pytest.raises(ValidationError):
        Settings(fault_target="accounts", fault_kind="delay")
    with pytest.raises(ValidationError):
        Settings(faults=True, mode="secured")
    with pytest.raises(ValidationError):
        Settings(urls={"gateway": "http://127.0.0.1:8090"})
