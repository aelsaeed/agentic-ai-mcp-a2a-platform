"""Model response fixtures exercise the live gateway, A2A task and real MCP tools."""

import httpx
import pytest

from flagship.contracts import Balance
from flagship.model_providers import OpenAICompatible
from flagship.settings import Settings
from tests.contract.test_generic_client import body, headers, message
from tests.e2e.test_gateway import ask
from tests.wire import services


async def test_model_selects_several_scoped_tools_and_finishes_with_references(monkeypatch) -> None:
    calls = []

    async def scripted(self, instructions, payload, schema, *, max_tokens):
        if schema.__name__ == "Plan":
            return schema.model_validate({"intents": ["balance"]})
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
            action = {"action": "finish", "operation": "report", "refs": [0]}
        else:
            action = {"action": "finish", "operation": "highest_balance", "refs": [1, 2]}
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
        answer = await ask(http, "Compare the balances across my accounts")
    assert answer.status == "ok" and calls == [0, 1, 3, 3]
    outcome = answer.results[0]
    assert isinstance(outcome.evidence.data, Balance)
    assert outcome.evidence.data.account.account_id == "AC-1002"
    assert outcome.analysis.operation == "highest_balance"
    assert "$8,400.00" in outcome.analysis.summary
    assert len(outcome.analysis.evidence) == 2


@pytest.mark.parametrize(
    "action",
    [
        {"action": "call", "tool": "get_account_balance", "arguments": {"customer_id": "override"}},
        {"action": "call", "tool": "get_payment_status", "arguments": {}},
        {"action": "call", "tool": "get_account_balance", "arguments": {"account_id": "AC-1001"}},
        {"action": "finish", "refs": [4]},
    ],
)
async def test_model_output_cannot_override_scope_or_invent_evidence(monkeypatch, action) -> None:
    async def scripted(self, instructions, payload, schema, *, max_tokens):
        if schema.__name__ == "Plan":
            return schema.model_validate({"intents": ["balance"]})
        return schema.model_validate(action)

    monkeypatch.setattr(OpenAICompatible, "structured", scripted)
    async with (
        services(Settings(mode="demo", model_mode="openai")) as stack,
        httpx.AsyncClient(
            base_url=stack.settings.urls["gateway"],
            trust_env=False,
        ) as http,
    ):
        answer = await ask(http, "Compare available balances using AC-2002")
    assert answer.status == "failed"
    assert answer.results[0].error == "model_error" and answer.results[0].evidence is None


async def test_model_exclusions_prevent_negated_skill_calls(monkeypatch) -> None:
    async def scripted(self, instructions, payload, schema, *, max_tokens):
        assert schema.__name__ == "Plan"
        return schema.model_validate(
            {"intents": ["balance", "payment_limits"], "excluded": ["balance"]}
        )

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
