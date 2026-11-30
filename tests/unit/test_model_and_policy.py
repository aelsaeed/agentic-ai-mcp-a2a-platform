import asyncio
import json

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
        router = b"Semantic router" in request.content
        content = (
            '{"intents":["balance","balance","payment_limits"]}'
            if router
            else '{"reference":"self","comparison":"none"}'
        )
        tokens = 21 if router else 9
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": content}}],
                "usage": {"prompt_tokens": tokens, "completion_tokens": 8, "total_tokens": 29},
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
            == 30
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


@pytest.mark.parametrize(
    "prompt",
    [
        "Pull up Morgan's latest statement",
        "what are the recent transactions of my brother",
        "Show her balance",
        "How much is in my dad's account?",
        "List the payments for my roommate",
    ],
)
def test_third_party_record_requests_are_not_answered_with_own_records(prompt: str) -> None:
    decision = guard(prompt)
    assert decision is not None and decision.status == "clarification_required"


@pytest.mark.parametrize(
    "prompt",
    [
        "What's my balance?",
        "Show today's transactions",
        "What's Harbor's card replacement policy?",
        "My son's card is lost, how do I replace a card?",
        "Show this account balance",
        "Look up the balance on my sister's AC-2001",
        "Not sure what my balance is",
        "How do I raise my payment limit?",
        "Reset my password",
    ],
)
def test_own_requests_and_policy_questions_still_route(prompt: str) -> None:
    assert guard(prompt) is None and offline_intents(prompt)


@pytest.mark.parametrize(
    "prompt",
    [
        "Please raise the cap on my transfers",
        "I'd like to freeze my card",
        "Could you unlock my debit card?",
        "i want to move $50 to savings",
        "Cancel PM-1001",
    ],
)
def test_change_requests_are_unsupported(prompt: str) -> None:
    decision = guard(prompt)
    assert decision is not None and decision.status == "unsupported"


@pytest.mark.parametrize(
    "prompt,expected",
    [
        ("No need for transactions, show my spending", ["spending"]),
        ("Not the limits; give me my accounts", ["account_list"]),
        ("Exclude my balance and give me the status of PM-1001", ["payment_status"]),
        ("I do not want the balance, only payment limits", ["payment_limits"]),
    ],
)
def test_declined_clauses_are_excluded(prompt: str, expected: list[str]) -> None:
    assert offline_intents(prompt) == expected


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


@pytest.mark.parametrize(
    "prompt,expected",
    [
        # Selections among the customer's own accounts by amount.
        ("Which of my accounts holds the least?", "lowest_balance"),
        ("Which one of my accounts has the most money in it?", "highest_balance"),
        ("Between my two accounts, which has more cash?", "highest_balance"),
        ("Compare my balances", "highest_balance"),
        # Ordinary uses of the same words are not comparisons (D3).
        ("What's my balance and the most I can send in a day?", "none"),
        ("Show my balance and my most recent purchases", "none"),
        ("Show my balance, at least for checking", "none"),
        ("I want to compare your checking products.", "none"),
        ("Which accounts do you offer with the lowest fees?", "none"),
        ("List all my accounts", "none"),
    ],
)
def test_offline_comparison_is_structural_and_ignores_ordinary_superlatives(
    prompt, expected
) -> None:
    from flagship.policies import offline_comparison

    assert offline_comparison(prompt, offline_intents(prompt)) == expected


async def test_planner_asks_narrow_facets_only_for_private_reads() -> None:
    calls: list[str] = []

    def reply(content: str) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    def scripted(intents: str, facets: str):
        def respond(request: httpx.Request) -> httpx.Response:
            system = json.loads(request.content)["messages"][0]["content"]
            if system.lstrip().startswith("Semantic router"):
                calls.append("router")
                return reply('{"disposition":"route","intents":' + intents + ',"excluded":[]}')
            calls.append("facets")
            return reply(facets)

        return respond

    other = '{"reference":"other_person","comparison":"none"}'
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(scripted('["balance"]', other))
    ) as http:
        model = OpenAICompatible(Settings(model_mode="openai"), http, Telemetry("test"))
        plan = await model.plan("Balance for my cousin please")
        assert (plan.reference, calls) == ("other_person", ["router", "facets"])
        # An ID elsewhere in the text no longer overrides the model's reference judgement.
        # Trusted code exempts only reads bound to an explicit ID, after binding.
        assert (await model.plan("Balance for my cousin and PM-1001")).reference == "other_person"

    calls.clear()
    general = scripted('["support_policy"]', other)
    async with httpx.AsyncClient(transport=httpx.MockTransport(general)) as http:
        model = OpenAICompatible(Settings(model_mode="openai"), http, Telemetry("test"))
        plan = await model.plan("How is a lost card replaced?")
        assert (plan.reference, plan.comparison, calls) == ("self", "none", ["router"])

    invalid = scripted('["balance"]', '{"reference":"self","comparison":"average_balance"}')
    async with httpx.AsyncClient(transport=httpx.MockTransport(invalid)) as http:
        model = OpenAICompatible(Settings(model_mode="openai"), http, Telemetry("test"))
        with pytest.raises(ModelError):
            await model.plan("Average my balances")
