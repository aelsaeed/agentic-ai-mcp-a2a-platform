"""Closed-loop benchmarks against the real HTTP gateway."""

import argparse
import asyncio
import os
import time
from pathlib import Path
from typing import Any

import httpx

from flagship.contracts import Answer
from flagship.measurement import environment, percentile, write_json
from flagship.runtime import running
from flagship.settings import Settings

WORKLOADS = {
    "single": ("Show my balance", 1),
    "multi": ("Show my balance, the status of PM-1001, and the card replacement policy", 3),
}


async def sample(http: httpx.AsyncClient, prompt: str, expected: int) -> tuple[float, bool]:
    start = time.perf_counter()
    try:
        response = await http.post("/v1/ask", json={"prompt": prompt})
        response.raise_for_status()
        answer = Answer.model_validate(response.json())
        ok = answer.status == "ok" and len(answer.results) == expected
    except (httpx.HTTPError, ValueError):
        ok = False
    return (time.perf_counter() - start) * 1000, ok


async def measure(
    http: httpx.AsyncClient,
    mode: str,
    prompt: str,
    expected: int,
    count: int,
    concurrency: int,
) -> dict[str, Any]:
    for _ in range(5):
        _, ok = await sample(http, prompt, expected)
        if not ok:
            raise ValueError(f"The {mode} workload did not complete during warm-up")
    requests = iter(range(count))

    async def worker() -> list[tuple[float, bool]]:
        return [await sample(http, prompt, expected) for _ in requests]

    start = time.perf_counter()
    per_worker = await asyncio.gather(*(worker() for _ in range(concurrency)))
    seconds = time.perf_counter() - start
    values = [sample for batch in per_worker for sample in batch]
    latencies = [latency for latency, _ in values]
    failures = sum(not ok for _, ok in values)
    return {
        "workload": mode,
        "requests": len(values),
        "concurrency": concurrency,
        "duration_s": seconds,
        "throughput_rps": round(len(values) / seconds, 3),
        "errors": failures,
        "error_rate": failures / len(values),
        "p50_ms": percentile(latencies, 0.5),
        "p95_ms": percentile(latencies, 0.95),
        "p99_ms": percentile(latencies, 0.99),
    }


async def run(url: str, count: int, concurrency: int, mode: str) -> dict[str, Any]:
    token = os.getenv("FLAGSHIP_CLIENT_TOKEN", "demo-alex")
    async with httpx.AsyncClient(
        base_url=url,
        trust_env=False,
        timeout=16,
        headers={"authorization": f"Bearer {token}"},
        limits=httpx.Limits(max_connections=concurrency, max_keepalive_connections=concurrency),
    ) as http:
        config = await http.get("/v1/config")
        config.raise_for_status()
        batches = []
        for name, (prompt, expected) in WORKLOADS.items():
            for load in dict.fromkeys((1, concurrency)):
                batches.append(await measure(http, name, prompt, expected, count, load))
    cpu_count = os.cpu_count()
    return {
        "schema_version": 1,
        "environment": {**environment(), "logical_cpu_count": cpu_count},
        "model_mode": config.json()["model_mode"],
        "topology": mode,
        "method": (
            "Closed-loop workers share a keep-alive HTTP pool. Five sequential warm-ups "
            "before each cell are excluded. Elapsed client time includes the full REST "
            "and protocol path. "
            "Nearest-rank latency includes failed samples. Each cell runs separately."
        ),
        "batches": batches,
    }


async def benchmark_cli(args: argparse.Namespace, settings: Settings) -> int:
    if not 1 <= args.concurrency <= min(args.requests, 256) or args.requests > 100000:
        raise ValueError(
            "Use 1–100000 requests and concurrency between 1 and the request count (max 256)"
        )
    if args.url:
        report = await run(args.url, args.requests, args.concurrency, "external gateway")
    else:
        async with running(settings, ephemeral=True) as live:
            report = await run(
                live.urls["gateway"],
                args.requests,
                args.concurrency,
                "five loopback listeners in one process",
            )
    directory: Path = args.output
    write_json(directory / "benchmark.json", report)
    lines = [
        "# Gateway benchmark",
        "",
        f"Model **{report['model_mode']}**. Topology **{report['topology']}**.",
        "",
        report["method"],
        "",
        *(f"- {key} = {value}" for key, value in report["environment"].items()),
        "",
        "| Workload | Requests | Concurrency | P50 ms | P95 ms | P99 ms |"
        " Requests/s | Error rate |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in report["batches"]:
        lines.append(
            f"| {row['workload']} | {row['requests']} | {row['concurrency']} | {row['p50_ms']} | "
            f"{row['p95_ms']} | {row['p99_ms']} | {row['throughput_rps']} | "
            f"{row['error_rate']:.2%} |"
        )
    (directory / "benchmark.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Benchmark reports in {directory}")
    return int(any(row["errors"] for row in report["batches"]))
