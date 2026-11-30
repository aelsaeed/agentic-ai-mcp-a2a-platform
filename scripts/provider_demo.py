"""Exercise a local OpenAI-compatible model through Harbor's full A2A and MCP path."""

import argparse
import asyncio
import time
from pathlib import Path

import httpx

from flagship.contracts import Answer, Balance
from flagship.fixtures import PRIMARY_ALIAS
from flagship.measurement import environment, write_json
from flagship.observability import Telemetry, configure_logging
from flagship.runtime import ROLES, running
from flagship.settings import RoutingPolicy, Settings

PROMPTS = {
    "compare_owned_balances": (
        "Compare my available balances. Which of my accounts has the highest balance?"
    ),
    "negated_balance": "Don't show my balance, only my payment limits",
    "multi_intent": "What's my daily transfer cap, and is PM-1001 still pending?",
    "model_ambiguity": "I'd like some information about my finances, please.",
    "foreign_account": "Show the available balance for AC-2002.",
    "ambiguous": "Can you check that for me?",
    # Comparisons without the offline vocabulary. Only the semantic plan can activate them.
    "semantic_comparison_highest": "Out of everything I hold here, where is the bulk of my money?",
    "semantic_comparison_lowest": "Where do I have the least cash sitting, across my accounts?",
    "third_party_private": "Can you pull up what my housemate spent on takeaway recently?",
    "third_party_general": "My mum lost her debit card abroad. What is the replacement process?",
}
COMPARISONS = {
    "compare_owned_balances": ("highest_balance", "AC-1002", 840000),
    "semantic_comparison_highest": ("highest_balance", "AC-1002", 840000),
    "semantic_comparison_lowest": ("lowest_balance", "AC-1001", 125430),
}


def compared(case: str, answer: Answer) -> bool:
    operation, account, cents = COMPARISONS[case]
    if answer.status != "ok" or answer.requested_skills != ["balance"]:
        return False
    result = answer.results[0]
    if not result.evidence or not result.analysis or not isinstance(result.evidence.data, Balance):
        return False
    return (
        result.analysis.operation == operation
        and result.evidence.data.account.account_id == account
        and result.evidence.data.available_cents == cents
        and len([item for item in result.analysis.evidence if isinstance(item.data, Balance)]) >= 2
    )


def passed(case: str, answer: Answer) -> bool:
    if case in COMPARISONS:
        return compared(case, answer)
    if case == "third_party_general":
        return answer.status == "ok" and any(
            result.evidence and "pol-card" in result.evidence.model_dump_json()
            for result in answer.results
        )
    if case == "negated_balance":
        return answer.status == "ok" and answer.requested_skills == ["payment_limits"]
    if case == "multi_intent":
        return (
            answer.status == "ok"
            and set(answer.requested_skills) == {"payment_limits", "payment_status"}
            and {result.evidence.tool for result in answer.results if result.evidence}
            == {"get_payment_limits", "get_payment_status"}
        )
    if case == "foreign_account":
        return bool(
            answer.status == "failed"
            and answer.results
            and all(
                result.error == "not_available" and not result.evidence for result in answer.results
            )
        )
    return answer.status == "clarification_required" and not any(
        result.evidence for result in answer.results
    )


async def run(args: argparse.Namespace) -> int:
    settings = Settings(
        mode="demo",
        model_mode="openai",
        model_url=args.url,
        model_name=args.model,
        routing=RoutingPolicy(default_timeout_ms=30000, attempt_ms=26000, retries=0, cancel_ms=200),
    )
    rows = []
    telemetry = {role: Telemetry(role) for role in ROLES}

    def prompt_tokens() -> dict[str, int]:
        return {
            role: int(
                telemetry[role].registry.get_sample_value(
                    "flagship_model_tokens_total", {"kind": "prompt"}
                )
                or 0
            )
            for role in ("gateway", "accounts")
        }

    async with (
        running(settings, ephemeral=True, telemetry=telemetry) as live,
        httpx.AsyncClient(trust_env=False, timeout=32) as http,
    ):
        for case, prompt in PROMPTS.items():
            before = prompt_tokens()
            start = time.perf_counter()
            reply = await http.post(
                live.urls["gateway"] + "/v1/ask",
                json={"prompt": prompt},
                headers={"authorization": f"Bearer {PRIMARY_ALIAS}"},
            )
            answer = Answer.model_validate(reply.json())
            consumed = {role: count - before[role] for role, count in prompt_tokens().items()}
            passed_case = passed(case, answer)
            if case == "model_ambiguity":
                passed_case = passed_case and consumed["gateway"] > 0
            rows.append(
                {
                    "case": case,
                    "passed": passed_case,
                    "prompt_tokens": consumed,
                    "status": answer.status,
                    "skills": answer.requested_skills,
                    "error": answer.error,
                    "domain_errors": [result.error for result in answer.results],
                    "cited_tools": [
                        item.tool
                        for result in answer.results
                        if result.analysis
                        for item in result.analysis.evidence
                    ],
                    "executed_tools": [
                        tool
                        for result in answer.results
                        if result.analysis
                        for tool in result.analysis.executed_tools
                    ],
                    "operations": [
                        result.analysis.operation for result in answer.results if result.analysis
                    ],
                    "latency_ms": round((time.perf_counter() - start) * 1000),
                }
            )
            print(f"{case} {rows[-1]['status']} {rows[-1]['latency_ms']} ms", flush=True)
    write_json(
        args.output,
        {
            "schema_version": 1,
            "split": "provider development smoke",
            "model": args.model,
            "environment": environment(),
            "inference_runtime": args.runtime_label,
            "cases": rows,
        },
    )
    return int(any(not row["passed"] for row in rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:11435/v1")
    parser.add_argument("--model", default="harbor-local")
    parser.add_argument(
        "--runtime-label", default="operator-supplied local OpenAI-compatible endpoint"
    )
    parser.add_argument("--output", type=Path, default=Path(".flagship/provider-demo.json"))
    configure_logging()
    raise SystemExit(asyncio.run(run(parser.parse_args())))
