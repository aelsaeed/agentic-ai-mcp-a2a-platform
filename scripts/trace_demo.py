"""Capture an end-to-end Jaeger trace and confirm Prometheus scraped the services."""

import argparse
import json
import time
from collections import Counter
from pathlib import Path

import httpx

from flagship.cli import DEFAULT_PROMPT
from flagship.contracts import Answer
from flagship.measurement import write_json
from flagship.runtime import ROLES


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, default=Path(".flagship/trace-demo.json"))
    args = cli.parse_args()
    with httpx.Client(trust_env=False, timeout=4) as http:
        response = http.post(
            "http://127.0.0.1:8090/v1/ask",
            headers={"authorization": "Bearer demo-alex"},
            json={"prompt": DEFAULT_PROMPT},
        )
        response.raise_for_status()
        answer = Answer.model_validate(response.json())
        if answer.status != "ok" or len(answer.results) != 3:
            raise ValueError("Expected all three domains to respond")
        deadline = time.monotonic() + 20
        trace = None
        while time.monotonic() < deadline:
            reply = http.get(f"http://127.0.0.1:16686/api/traces/{answer.trace_id}")
            if reply.is_success and reply.json().get("data"):
                candidate = reply.json()["data"][0]
                names = {item["serviceName"] for item in candidate["processes"].values()}
                if names >= set(ROLES):
                    trace = candidate
                    break
            time.sleep(0.25)
        if trace is None:
            raise RuntimeError("Jaeger did not receive spans from all five services")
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
        query = 'up{job="flagship"}'
        targets = {}
        scrape_deadline = time.monotonic() + 10
        while time.monotonic() < scrape_deadline:
            response = http.get("http://127.0.0.1:9090/api/v1/query", params={"query": query})
            response.raise_for_status()
            targets = {
                item["metric"]["service"]: int(item["value"][1])
                for item in response.json()["data"]["result"]
            }
            if targets == dict.fromkeys(ROLES, 1):
                break
            time.sleep(0.25)
        if len(tool_edges) != 3 or targets != dict.fromkeys(ROLES, 1):
            raise RuntimeError("The three tool spans and five Prometheus targets must be present")
        evidence = {
            "trace_id": answer.trace_id,
            "correlation_id": answer.correlation_id,
            "services": sorted(names),
            "span_counts": dict(operations),
            "tool_parent_edges": sorted(tool_edges, key=lambda item: item["child"]),
            "prometheus_targets_up": targets,
        }
        write_json(args.output, evidence)
        print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    main()
