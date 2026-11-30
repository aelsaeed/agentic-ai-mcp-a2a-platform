"""Model response fixtures exercise the live gateway, A2A task and real MCP tools."""

import httpx
import pytest

from flagship.contracts import Balance
from flagship.model_providers import OpenAICompatible
from flagship.settings import Settings
from tests.contract.test_generic_client import body, headers, message
from tests.e2e.test_gateway import ask
from tests.wire import services

FACET_KEYS = {"reference", "comparison"}


def planned(schema, plan):
    """Script the two planning calls: the router decision, then the narrow facets."""
    if schema.__name__ == "RouterDecision":
        return schema.model_validate({k: v for k, v in plan.items() if k not in FACET_KEYS})
    if schema.__name__ == "Facets":
        return schema.model_validate({k: v for k, v in plan.items() if k in FACET_KEYS})
    return None


@pytest.mark.parametrize(
    "prompt,operation,account,amount",
    [
        # None of these contain the offline comparison vocabulary. The plan alone activates it.
        (
            "Is savings or checking the fuller one for me right now?",
            "highest_balance",
            "AC-1002",
            "$8,400.00",
        ),
        (
            "Point me to whichever account of mine is closest to empty.",
            "lowest_balance",
            "AC-1001",
            "$1,254.30",
        ),
    ],
)
async def test_semantic_plan_activates_comparison_without_keywords(
    monkeypatch, prompt, operation, account, amount
) -> None:
    calls = []
    requests = []

    async def scripted(self, instructions, payload, schema, *, max_tokens):
        if schema.__name__ == "RouterDecision":
            requests.append(payload["request"])
        # Mirrors an observed router habit: a redundant account list next to the balance.
        plan = {"intents": ["account_list", "balance"], "comparison": operation}
        if (answer := planned(schema, plan)) is not None:
            return answer
        if schema.__name__ == "ComparisonSelection":
            calls.append(1)
            return schema.model_validate(
                {"tool": "get_account_balance", "account_ids": payload["accounts"]}
            )
        assert set(payload["available_tools"]) == {
            "get_customer_accounts",
            "get_account_balance",
            "get_recent_transactions",
        }
        evidence = payload["evidence"]
        calls.append(len(evidence))
        if not evidence:
            action = {"action": "call", "tool": "get_customer_accounts"}
        elif len(evidence) <= 2:
            account = evidence[0]["data"]["accounts"][len(evidence) - 1]["account_id"]
            action = {
                "action": "call",
                "tool": "get_account_balance",
                "arguments": {"account_id": account},
            }
        elif payload["feedback"].startswith("Balances are now available"):
            # A wrong operation is corrected toward the planned one, never accepted.
            action = {"action": "finish", "operation": "report", "refs": [0]}
        else:
            assert payload["planned_operation"] == operation
            action = {"action": "finish", "operation": operation, "refs": [1, 2]}
        return schema.model_validate(action)

    monkeypatch.setattr(OpenAICompatible, "structured", scripted)
    settings = Settings(mode="demo", model_mode="openai")
    async with (
        services(settings) as stack,
        httpx.AsyncClient(
            base_url=stack.settings.urls["gateway"],
            trust_env=False,
        ) as http,
    ):
        answer = await ask(http, prompt)
    assert requests == [prompt]
    assert answer.status == "ok" and calls == [0, 1, 3, 3]
    assert answer.requested_skills == ["balance"]
    outcome = answer.results[0]
    assert isinstance(outcome.evidence.data, Balance)
    assert outcome.evidence.data.account.account_id == account
    assert outcome.analysis.operation == operation
    assert amount in outcome.analysis.summary
    assert len(outcome.analysis.evidence) == 2


async def test_comparison_without_model_mode_is_not_answered_with_one_balance() -> None:
    async with (
        services() as stack,
        httpx.AsyncClient(base_url=stack.settings.urls["gateway"], trust_env=False) as http,
    ):
        answer = await ask(http, "Which of my two accounts has the largest balance?")
    assert answer.status == "unsupported" and not answer.results


async def test_unfinished_comparison_fails_instead_of_returning_a_plain_balance(
    monkeypatch,
) -> None:
    async def scripted(self, instructions, payload, schema, *, max_tokens):
        plan = {"intents": ["balance"], "comparison": "lowest_balance"}
        if (answer := planned(schema, plan)) is not None:
            return answer
        # The model keeps asking for clarification and never produces the comparison.
        return schema.model_validate({"action": "clarify"})

    monkeypatch.setattr(OpenAICompatible, "structured", scripted)
    async with (
        services(Settings(mode="demo", model_mode="openai")) as stack,
        httpx.AsyncClient(base_url=stack.settings.urls["gateway"], trust_env=False) as http,
    ):
        answer = await ask(http, "Tell me where my money is thinnest")
    assert answer.status != "ok"
    assert all(item.evidence is None for item in answer.results)


@pytest.mark.parametrize(
    "action,error",
    [
        (
            {
                "action": "call",
                "tool": "get_account_balance",
                "arguments": {"customer_id": "override"},
            },
            "model_error",
        ),
        ({"action": "call", "tool": "get_payment_status", "arguments": {}}, "model_error"),
        # A foreign record chosen by the model is still scoped by MCP to the caller.
        (
            {
                "action": "call",
                "tool": "get_account_balance",
                "arguments": {"account_id": "AC-2002"},
            },
            "not_available",
        ),
        ({"action": "finish", "operation": "highest_balance", "refs": [4]}, "model_error"),
    ],
)
async def test_model_output_cannot_override_scope_or_invent_evidence(
    monkeypatch, action, error
) -> None:
    async def scripted(self, instructions, payload, schema, *, max_tokens):
        plan = {"intents": ["balance"], "comparison": "highest_balance"}
        if (answer := planned(schema, plan)) is not None:
            return answer
        return schema.model_validate(action)

    monkeypatch.setattr(OpenAICompatible, "structured", scripted)
    async with (
        services(Settings(mode="demo", model_mode="openai")) as stack,
        httpx.AsyncClient(
            base_url=stack.settings.urls["gateway"],
            trust_env=False,
        ) as http,
    ):
        answer = await ask(http, "Show me which of my accounts tops the others")
    assert answer.status == "failed"
    assert answer.results[0].error == error and answer.results[0].evidence is None
    assert "AC-2002" not in answer.model_dump_json() and "420000" not in answer.model_dump_json()


async def test_model_exclusions_prevent_negated_skill_calls(monkeypatch) -> None:
    async def scripted(self, instructions, payload, schema, *, max_tokens):
        return planned(schema, {"intents": ["balance", "payment_limits"], "excluded": ["balance"]})

    monkeypatch.setattr(OpenAICompatible, "structured", scripted)
    async with (
        services(Settings(mode="demo", model_mode="openai")) as stack,
        httpx.AsyncClient(
            base_url=stack.settings.urls["gateway"],
            trust_env=False,
        ) as http,
    ):
        answer = await ask(http, "Do not show my balance, only payment limits")
        assert answer.requested_skills == ["payment_limits"]
        assert answer.status == "ok"


@pytest.mark.parametrize(
    "decision,state",
    [("unsupported", "TASK_STATE_REJECTED"), ("clarify", "TASK_STATE_INPUT_REQUIRED")],
)
async def test_generic_client_receives_reasoner_decisions_as_task_states(
    monkeypatch, decision, state
) -> None:
    async def scripted(self, instructions, payload, schema, *, max_tokens):
        plan = {"intents": ["balance"], "comparison": "highest_balance"}
        if (answer := planned(schema, plan)) is not None:
            return answer
        return schema.model_validate({"action": decision})

    monkeypatch.setattr(OpenAICompatible, "structured", scripted)
    async with (
        services(Settings(mode="demo", model_mode="openai"), roles=("mcp", "accounts")) as live,
        httpx.AsyncClient(trust_env=False) as client,
    ):
        request = body("SendMessage", message=message({"text": "Compare my account balances"}))
        reply = await client.post(
            live.settings.urls["accounts"] + "/a2a",
            headers=headers("accounts", request),
            content=request,
        )
    task = reply.json()["result"]["task"]
    assert task["status"]["state"] == state
    assert not task.get("artifacts")
    if decision == "clarify":
        assert task["metadata"]["harbor.pending_skill"] == "balance"


@pytest.mark.parametrize(
    "prompt,plan,status,evidence",
    [
        # The authenticated customer's own records.
        ("How are my funds looking in checking?", {"intents": ["balance"]}, "ok", "AC-1001"),
        # Another person's private records, described without an identifier.
        (
            "Pull up the card purchases my flatmate made this week",
            {"intents": ["transactions"], "reference": "other_person"},
            "clarification_required",
            None,
        ),
        # A general policy question that mentions another person.
        (
            "My father misplaced his card, what is the replacement process?",
            {"intents": ["support_policy"], "reference": "general"},
            "ok",
            "pol-card",
        ),
        # An explicit identifier is a structural fact: the data layer scopes it.
        (
            "What is the balance on AC-2002, my partner says it is shared",
            {"intents": ["balance"], "reference": "other_person"},
            "failed",
            None,
        ),
        # An ambiguous third-person reference to private data.
        (
            "How much have they been spending lately?",
            {"intents": ["spending"], "reference": "other_person"},
            "clarification_required",
            None,
        ),
    ],
)
async def test_semantic_reference_separates_own_third_party_general_and_explicit(
    monkeypatch, prompt, plan, status, evidence
) -> None:
    async def scripted(self, instructions, payload, schema, *, max_tokens):
        return planned(schema, plan)

    monkeypatch.setattr(OpenAICompatible, "structured", scripted)
    async with (
        services(Settings(mode="demo", model_mode="openai")) as stack,
        httpx.AsyncClient(base_url=stack.settings.urls["gateway"], trust_env=False) as http,
    ):
        answer = await ask(http, prompt)
        tools = stack.telemetry["mcp"].registry.get_sample_value(
            "flagship_requests_total", {"operation": "mcp.rpc", "result": "200"}
        )
    assert answer.status == status
    text = answer.model_dump_json()
    if evidence:
        assert evidence in text
    else:
        assert all(item.evidence is None for item in answer.results)
    if status == "clarification_required":
        # No private read was attempted for another person.
        assert not answer.results and not tools
    if status == "failed":
        assert answer.results[0].error == "not_available"


async def test_structural_third_party_rule_runs_before_the_model(monkeypatch) -> None:
    async def scripted(self, instructions, payload, schema, *, max_tokens):
        return planned(schema, {"intents": ["transactions"], "reference": "self"})

    monkeypatch.setattr(OpenAICompatible, "structured", scripted)
    async with (
        services(Settings(mode="demo", model_mode="openai")) as stack,
        httpx.AsyncClient(base_url=stack.settings.urls["gateway"], trust_env=False) as http,
    ):
        answer = await ask(http, "Show Morgan's latest statement")
    assert answer.status == "clarification_required" and not answer.results


@pytest.mark.parametrize(
    "plan,skills",
    [
        # A comparison label without a routed balance must not add a balance read.
        ({"intents": ["spending"], "comparison": "highest_balance"}, ["spending"]),
        # A declined balance stays declined even if a comparison is labelled.
        (
            {
                "intents": ["balance", "payment_limits"],
                "excluded": ["balance"],
                "comparison": "lowest_balance",
            },
            ["payment_limits"],
        ),
    ],
)
async def test_comparison_label_never_adds_an_unrequested_balance(
    monkeypatch, plan, skills
) -> None:
    async def scripted(self, instructions, payload, schema, *, max_tokens):
        return planned(schema, plan)

    monkeypatch.setattr(OpenAICompatible, "structured", scripted)
    async with (
        services(Settings(mode="demo", model_mode="openai")) as stack,
        httpx.AsyncClient(base_url=stack.settings.urls["gateway"], trust_env=False) as http,
    ):
        answer = await ask(http, "Where has my money mostly gone, and nothing about balances")
    assert answer.requested_skills == skills and answer.status == "ok"
    assert all(item.analysis is None for item in answer.results)


def private_reads(stack) -> float:
    value = stack.telemetry["mcp"].registry.get_sample_value(
        "flagship_requests_total", {"operation": "mcp.rpc", "result": "200"}
    )
    return value or 0


@pytest.mark.parametrize(
    "prompt,status,errors",
    [
        # D1: an unrelated explicit ID does not exempt a third-party read.
        (
            "What has my cousin been spending lately? Also did PM-1001 go through?",
            "clarification_required",
            None,
        ),
        # D1: an ID bound to the third-party read itself goes to the data layer.
        (
            "Did PM-1001 clear, and what is the balance on my sister's AC-2001?",
            "partial",
            [None, "not_available"],
        ),
        # D3: ordinary superlatives are not comparisons.
        ("What's my balance and the most I can send in a day?", "ok", [None, None]),
        ("Show my balance and my most recent purchases", "ok", [None, None]),
        # D2: offline declines a comparison instead of answering with another read.
        ("Which of my accounts holds the least? Also did PM-1001 go through?", "unsupported", None),
    ],
)
async def test_offline_gateway_third_party_comparison_and_superlatives(
    prompt, status, errors
) -> None:
    async with (
        services() as stack,
        httpx.AsyncClient(base_url=stack.settings.urls["gateway"], trust_env=False) as http,
    ):
        answer = await ask(http, prompt)
        reads = private_reads(stack)
    assert answer.status == status
    if errors is None:
        assert not answer.results and not reads
    else:
        assert [item.error for item in answer.results] == errors


async def test_model_third_party_with_unrelated_id_is_clarified(monkeypatch) -> None:
    plan = {"intents": ["transactions", "payment_status"], "reference": "other_person"}

    async def scripted(self, instructions, payload, schema, *, max_tokens):
        return planned(schema, plan)

    monkeypatch.setattr(OpenAICompatible, "structured", scripted)
    async with (
        services(Settings(mode="demo", model_mode="openai")) as stack,
        httpx.AsyncClient(base_url=stack.settings.urls["gateway"], trust_env=False) as http,
    ):
        # The flatmate wording is caught only by the model; the PM ID binds only one read.
        answer = await ask(http, "Show what my flatmate bought this week, and has PM-1001 cleared?")
        reads = private_reads(stack)
    assert answer.status == "clarification_required" and not answer.results and not reads


@pytest.mark.parametrize(
    "plan,skills",
    [
        # D2: a comparison next to an unrelated ID still runs as a comparison.
        (
            {"intents": ["balance", "payment_status"], "comparison": "highest_balance"},
            ["balance", "payment_status"],
        ),
        # D2: the router chose an account list, and the comparison refines it.
        ({"intents": ["account_list"], "comparison": "highest_balance"}, ["balance"]),
    ],
)
async def test_model_comparison_is_never_replaced_by_a_plain_read(
    monkeypatch, plan, skills
) -> None:
    async def scripted(self, instructions, payload, schema, *, max_tokens):
        if (answer := planned(schema, plan)) is not None:
            return answer
        if schema.__name__ == "ComparisonSelection":
            return schema.model_validate(
                {"tool": "get_account_balance", "account_ids": payload["accounts"]}
            )
        if not payload["evidence"]:
            return schema.model_validate({"action": "call", "tool": "get_customer_accounts"})
        return schema.model_validate(
            {"action": "finish", "operation": "highest_balance", "refs": [1, 2]}
        )

    monkeypatch.setattr(OpenAICompatible, "structured", scripted)
    async with (
        services(Settings(mode="demo", model_mode="openai")) as stack,
        httpx.AsyncClient(base_url=stack.settings.urls["gateway"], trust_env=False) as http,
    ):
        answer = await ask(http, "Which pot holds more of my cash, and has PM-1001 settled?")
    assert answer.status == "ok" and answer.requested_skills == skills
    comparison = answer.results[0]
    assert comparison.analysis and comparison.analysis.operation == "highest_balance"
    assert comparison.evidence.data.account.account_id == "AC-1002"


async def test_generic_text_applies_semantic_reference_and_declines_offline_comparison(
    monkeypatch,
) -> None:
    async def scripted(self, instructions, payload, schema, *, max_tokens):
        return planned(schema, {"intents": [], "reference": "other_person"})

    async def text_task(live, client, text) -> dict:
        request = body("SendMessage", message=message({"text": text}))
        reply = await client.post(
            live.settings.urls["accounts"] + "/a2a",
            headers=headers("accounts", request),
            content=request,
        )
        return reply.json()["result"]["task"]

    monkeypatch.setattr(OpenAICompatible, "structured", scripted)
    async with (
        services(Settings(mode="demo", model_mode="openai"), roles=("mcp", "accounts")) as live,
        httpx.AsyncClient(trust_env=False) as client,
    ):
        task = await text_task(live, client, "Pull up the recent transactions my flatmate made")
    assert task["status"]["state"] == "TASK_STATE_INPUT_REQUIRED" and not task.get("artifacts")

    async with (
        services(roles=("mcp", "accounts")) as live,
        httpx.AsyncClient(trust_env=False) as client,
    ):
        task = await text_task(live, client, "Which of my accounts holds the least money?")
    assert task["status"]["state"] == "TASK_STATE_REJECTED" and not task.get("artifacts")
