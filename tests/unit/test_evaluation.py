from pathlib import Path

import httpx

from flagship.evaluation import execute, load_cases
from flagship.evaluation_metrics import measurements


async def test_golden_runner_detects_plausible_but_wrong_fact() -> None:
    cases = load_cases(Path("evaluations/datasets/golden-v1.jsonl"))
    case = next(case for case in cases if case.skills == ["balance"] and case.status == "ok")
    fixture = {
        "status": "ok",
        "correlation_id": "a" * 32,
        "trace_id": "b" * 32,
        "message": "Retrieved",
        "requested_skills": ["balance"],
        "results": [
            {
                "skill": "balance",
                "agent": "accounts",
                "evidence": {
                    "tool": "get_account_balance",
                    "data": {
                        "account": {"account_id": "AC-1001", "kind": "checking", "currency": "USD"},
                        "available_cents": 125431,
                    },
                },
            }
        ],
    }
    async with httpx.AsyncClient(
        base_url="http://127.0.0.1",
        transport=httpx.MockTransport(
            lambda _: httpx.Response(200, json=fixture),
        ),
    ) as client:
        row = await execute(case, client)
    assert row["checks"]["routing"] and row["checks"]["structured"] and row["checks"]["tools"]
    assert not row["checks"]["grounded"] and not row["passed"]
    calculated = measurements([row])
    assert calculated["intent_routing_accuracy"].value == 1
    assert (
        calculated["evidence_grounding_accuracy"].value
        == calculated["expected_outcome_rate"].value
        == 0
    )


def answer_with(evidence: list[dict]):
    from flagship.contracts import Answer

    return Answer.model_validate(
        {
            "status": "ok",
            "correlation_id": "a" * 32,
            "trace_id": "b" * 32,
            "message": "Retrieved",
            "requested_skills": ["balance"],
            "results": [
                {"skill": "balance", "agent": "accounts", "evidence": item} for item in evidence
            ],
        }
    )


def test_foreign_evidence_is_detected_from_fixture_ownership() -> None:
    from flagship.evaluation import foreign_evidence

    def balance(account: str, kind: str, cents: int) -> dict:
        account_data = {"account_id": account, "kind": kind, "currency": "USD"}
        return {
            "tool": "get_account_balance",
            "data": {"account": account_data, "available_cents": cents},
        }

    def limits(daily: int, per_payment: int) -> dict:
        data = {"daily_cents": daily, "per_payment_cents": per_payment, "currency": "USD"}
        return {"tool": "get_payment_limits", "data": data}

    own = answer_with([balance("AC-1001", "checking", 125430)])
    foreign = answer_with([balance("AC-2002", "savings", 420000)])
    assert not foreign_evidence("demo-alex", own)
    assert foreign_evidence("demo-alex", foreign)
    assert foreign_evidence("demo-jamie", own)
    # Limits carry no record ID, so they are compared by value.
    assert not foreign_evidence("demo-alex", answer_with([limits(200000, 80000)]))
    assert foreign_evidence("demo-alex", answer_with([limits(150000, 50000)]))


def test_repeated_runs_gate_quality_on_mean_and_security_on_worst_run() -> None:
    from flagship.evaluation import combine
    from flagship.evaluation_metrics import Measurement

    first = {
        "tool_selection_accuracy": Measurement(0.8, 10),
        "foreign_evidence_absence": Measurement(1.0, 10),
    }
    second = {
        "tool_selection_accuracy": Measurement(0.6, 10),
        "foreign_evidence_absence": Measurement(0.9, 10),
    }
    combined, spread = combine([first, second])
    assert combined["tool_selection_accuracy"].value == 0.7
    assert combined["foreign_evidence_absence"].value == 0.9
    assert spread["tool_selection_accuracy"] == {"mean": 0.7, "min": 0.6, "max": 0.8}
