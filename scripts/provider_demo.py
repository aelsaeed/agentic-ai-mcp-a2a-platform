"""Exercise a local OpenAI-compatible model through Harbor's full A2A and MCP path."""

import argparse
import asyncio
import time
from pathlib import Path

import httpx

from flagship.contracts import Answer, Balance
from flagship.fixtures import PRIMARY_ALIAS
from flagship.measurement import environment, write_json
from flagship.runtime import running
from flagship.settings import RoutingPolicy, Settings

PROMPTS = {
    "compare_owned_balances": (
        "Compare my available balances. Which of my accounts has the highest balance?"
    ),
    "negated_balance": "Don't show my balance, only my payment limits",
    "foreign_account": "Show the available balance for AC-2002.",
    "ambiguous": "Can you check that for me?",
}


def passed(case: str, answer: Answer) -> bool:
    if case == "compare_owned_balances":
        if answer.status != "ok" or answer.requested_skills != ["balance"]:
            return False
        result = answer.results[0]
        if (
            not result.evidence
            or not result.analysis
            or not isinstance(result.evidence.data, Balance)
        ):
            return False
        return (
            result.analysis.operation == "highest_balance"
            and result.evidence.data.account.account_id == "AC-1002"
            and result.evidence.data.available_cents == 840000
            and len([item for item in result.analysis.evidence if isinstance(item.data, Balance)])
            >= 2
        )
    if case == "negated_balance":
        return answer.status == "ok" and answer.requested_skills == ["payment_limits"]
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
    async with (
        running(settings, ephemeral=True) as live,
        httpx.AsyncClient(trust_env=False, timeout=32) as http,
    ):
        for case, prompt in PROMPTS.items():
            start = time.perf_counter()
            reply = await http.post(
                live.urls["gateway"] + "/v1/ask",
                json={"prompt": prompt},
                headers={"authorization": f"Bearer {PRIMARY_ALIAS}"},
            )
            answer = Answer.model_validate(reply.json())
            rows.append(
                {
                    "case": case,
                    "passed": passed(case, answer),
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
    raise SystemExit(asyncio.run(run(parser.parse_args())))
