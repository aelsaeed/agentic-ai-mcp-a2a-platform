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
