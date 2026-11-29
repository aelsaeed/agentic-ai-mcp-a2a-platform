"""Capture a successful trace, a failed trace and the authenticated Prometheus scrape."""

import argparse
import json
import time
from collections import Counter
from pathlib import Path
from typing import Any

import httpx

from flagship.cli import DEFAULT_PROMPT
from flagship.contracts import Answer
from flagship.measurement import write_json
from flagship.runtime import ROLES
from flagship.security import client_token


def request_trace(http: httpx.Client, prompt: str) -> Answer:
    response = http.post(
        "http://127.0.0.1:8090/v1/ask",
        headers={"authorization": f"Bearer {client_token()}"},
        json={"prompt": prompt},
    )
    response.raise_for_status()
    return Answer.model_validate(response.json())


def wait_for_trace(
    http: httpx.Client,
    answer: Answer,
    operations: set[str],
    services: set[str],
) -> dict[str, Any]:
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        reply = http.get(f"http://127.0.0.1:16686/api/traces/{answer.trace_id}")
        if reply.is_success and reply.json().get("data"):
            trace = reply.json()["data"][0]
            names = {item["serviceName"] for item in trace["processes"].values()}
            spans = {span["operationName"] for span in trace["spans"]}
            if spans >= operations and names >= services:
                return trace
        time.sleep(0.25)
    raise RuntimeError("Jaeger did not receive the expected spans")


def verify_failure(http: httpx.Client) -> dict[str, object]:
    failed = request_trace(http, "Show the available balance for AC-2002.")
    if failed.status != "failed" or failed.results[0].error != "not_available":
        raise ValueError("Expected a typed, unsuccessful foreign-record task")
    trace = wait_for_trace(
        http,
        failed,
        {"gateway.ask", "route.branch", "tool.get_account_balance"},
        {"gateway", "accounts", "mcp"},
    )
    errors = []
    for span in trace["spans"]:
        tags = {tag["key"]: tag["value"] for tag in span["tags"]}
        if tags.get("error") is True or tags.get("otel.status_code") == "ERROR":
            errors.append(span["operationName"])
    if not {"route.branch", "tool.get_account_balance"} <= set(errors):
        raise RuntimeError("Missing error status from the branch or tool span")
    return {
        "trace_id": failed.trace_id,
        "correlation_id": failed.correlation_id,
        "error": "not_available",
        "error_operations": sorted(errors),
    }


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, default=Path(".flagship/trace-demo.json"))
    args = cli.parse_args()
    with httpx.Client(trust_env=False, timeout=4) as http:
        answer = request_trace(http, DEFAULT_PROMPT)
        if answer.status != "ok" or len(answer.results) != 3:
            raise ValueError("Expected all three domains to respond")
        trace = wait_for_trace(
            http,
            answer,
            {
                "gateway.ask",
                "tool.get_account_balance",
                "tool.get_payment_status",
                "tool.search_support_policies",
            },
            set(ROLES),
        )
        names = {item["serviceName"] for item in trace["processes"].values()}
        spans = {span["spanID"]: span for span in trace["spans"]}
        operations = Counter(span["operationName"] for span in spans.values())
        tool_edges = []
        for span in spans.values():
            if span["operationName"].startswith("tool."):
                parent_id = next(
                    ref["spanID"] for ref in span["references"] if ref["refType"] == "CHILD_OF"
                )
                parent = spans[parent_id]["operationName"]
                if parent != "mcp.rpc":
                    raise RuntimeError("An MCP tool span is missing its server parent")
                tool_edges.append({"parent": parent, "child": span["operationName"]})
        targets = {}
        scrape_deadline = time.monotonic() + 10
        while time.monotonic() < scrape_deadline:
            response = http.get(
                "http://127.0.0.1:9090/api/v1/query", params={"query": 'up{job="flagship"}'}
            )
            response.raise_for_status()
            targets = {
                item["metric"]["service"]: int(item["value"][1])
                for item in response.json()["data"]["result"]
            }
            if targets == dict.fromkeys(ROLES, 1):
                break
            time.sleep(0.25)
        if len(tool_edges) != 3 or targets != dict.fromkeys(ROLES, 1) or names != set(ROLES):
            raise RuntimeError("Expected five services, three tool parent links and five targets")
        evidence = {
            "trace_id": answer.trace_id,
            "correlation_id": answer.correlation_id,
            "services": sorted(names),
            "span_counts": dict(operations),
            "tool_parent_edges": sorted(tool_edges, key=lambda item: item["child"]),
            "prometheus_targets_up": targets,
            "failure": verify_failure(http),
        }
        write_json(args.output, evidence)
        print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    main()
