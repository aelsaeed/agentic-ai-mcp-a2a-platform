"""Repeated closed-loop and open-loop HTTP benchmarks with Docker resource samples."""

import argparse
import asyncio
import json
import os
import platform
import statistics
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import httpx

from flagship.contracts import Answer
from flagship.fixtures import PRIMARY_ALIAS
from flagship.measurement import environment, percentile, write_json
from flagship.runtime import running
from flagship.security import client_token
from flagship.settings import Settings

WORKLOADS = {
    "single": ("Show my balance", 1),
    "multi": ("Show my balance, the status of PM-1001, and the card replacement policy", 3),
}


@dataclass(frozen=True)
class Configuration:
    name: str
    concurrency: int
    arrival_rate: float | None = None


def configurations(concurrency: int, rates: list[float]) -> list[Configuration]:
    closed = [
        Configuration(name, clients)
        for name in WORKLOADS
        for clients in dict.fromkeys((1, concurrency))
    ]
    return closed + [Configuration(name, concurrency, rate) for name in WORKLOADS for rate in rates]


async def sample(http: httpx.AsyncClient, prompt: str, expected: int) -> bool:
    try:
        response = await http.post("/v1/ask", json={"prompt": prompt})
        response.raise_for_status()
        answer = Answer.model_validate(response.json())
        return answer.status == "ok" and len(answer.results) == expected
    except (httpx.HTTPError, ValueError):
        return False


async def measure(
    http: httpx.AsyncClient,
    config: Configuration,
    count: int,
    warmups: int,
) -> dict[str, Any]:
    prompt, expected = WORKLOADS[config.name]
    warmup_errors = 0
    for _ in range(warmups):
        warmup_errors += not await sample(http, prompt, expected)
    started = time.perf_counter()
    slots = asyncio.Semaphore(config.concurrency)

    async def request(arrival: float) -> tuple[float, bool, float]:
        async with slots:
            dispatch = time.perf_counter()
            ok = await sample(http, prompt, expected)
        return (time.perf_counter() - arrival) * 1000, ok, (dispatch - arrival) * 1000

    if config.arrival_rate is None:
        pending = iter(range(count))

        async def worker() -> list[tuple[float, bool, float]]:
            return [await request(time.perf_counter()) for _ in pending]

        workers = await asyncio.gather(*(worker() for _ in range(config.concurrency)))
        results = [row for worker_results in workers for row in worker_results]
    else:
        arrivals: list[asyncio.Task[tuple[float, bool, float]]] = []
        async with asyncio.TaskGroup() as group:
            for number in range(count):
                arrival = started + number / config.arrival_rate
                await asyncio.sleep(max(0, arrival - time.perf_counter()))
                arrivals.append(group.create_task(request(arrival)))
        results = [task.result() for task in arrivals]
    seconds = time.perf_counter() - started
    latencies = [row[0] for row in results]
    failures = sum(not row[1] for row in results)
    return {
        "requests": len(results),
        "warmup_errors": warmup_errors,
        "elapsed_s": seconds,
        "throughput_rps": len(results) / seconds,
        "errors": failures,
        "error_rate": failures / len(results),
        "p50_ms": percentile(latencies, 0.50),
        "p95_ms": percentile(latencies, 0.95),
        "p99_ms": percentile(latencies, 0.99),
        "dispatch_delay_p95_ms": percentile([row[2] for row in results], 0.95),
    }


def statistics_for(repetitions: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
    keys = ("p50_ms", "p95_ms", "p99_ms", "throughput_rps", "error_rate", "dispatch_delay_p95_ms")
    return {
        key: {
            "median": statistics.median(run[key] for run in repetitions),
            "minimum": min(run[key] for run in repetitions),
            "maximum": max(run[key] for run in repetitions),
        }
        for key in keys
    }


async def docker(*args: str) -> str:
    process = await asyncio.create_subprocess_exec(
        "docker",
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        async with asyncio.timeout(12):
            output, _stderr = await process.communicate()
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()
    if process.returncode:
        raise OSError("Docker sampling failed")
    return output.decode()


def memory_mib(value: str) -> float:
    size = value.split(" / ")[0].strip()
    for unit, factor in (
        ("GiB", 1024.0),
        ("MiB", 1.0),
        ("KiB", 1 / 1024),
        ("B", 1 / (1024 * 1024)),
    ):
        if size.endswith(unit):
            return float(size.removesuffix(unit)) * factor
    raise ValueError("Unrecognized Docker memory unit")


async def docker_samples(stop: asyncio.Event, project: str) -> dict[str, list[dict[str, float]]]:
    ids = (await docker("compose", "-p", project, "ps", "-q")).split()
    if not ids:
        raise ValueError("No running services in the requested Docker Compose project")
    samples: dict[str, list[dict[str, float]]] = defaultdict(list)
    while not stop.is_set():
        data = await docker("stats", "--no-stream", "--format", "{{json .}}", *ids)
        for line in data.splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            name = row["Name"].removeprefix(project + "-").rsplit("-", 1)[0]
            samples[name].append(
                {
                    "cpu_pct": float(row["CPUPerc"].removesuffix("%")),
                    "memory_mib": memory_mib(row["MemUsage"]),
                }
            )
        try:
            async with asyncio.timeout(2):
                await stop.wait()
        except TimeoutError:
            pass
    return dict(samples)


async def prometheus_profile(url: str | None) -> dict[str, float]:
    if not url:
        return {}
    expressions = {
        "mean_mcp_server_http_ms": (
            'sum(flagship_request_seconds_sum{operation="mcp.rpc"}) / '
            'sum(flagship_request_seconds_count{operation="mcp.rpc"}) * 1000'
        ),
        "mean_mcp_tool_ms": (
            "sum(flagship_tool_seconds_sum) / sum(flagship_tool_seconds_count) * 1000"
        ),
        "mean_sqlite_ms": (
            "sum(flagship_sqlite_seconds_sum) / sum(flagship_sqlite_seconds_count) * 1000"
        ),
        "mcp_http_requests_per_tool": (
            'sum(flagship_request_seconds_count{operation="mcp.rpc"}) / '
            "sum(flagship_tool_seconds_count)"
        ),
    }
    result: dict[str, float] = {}
    async with httpx.AsyncClient(base_url=url, trust_env=False, timeout=4) as http:
        for name, query in expressions.items():
            response = await http.get("/api/v1/query", params={"query": query})
            response.raise_for_status()
            rows = response.json()["data"]["result"]
            if rows and rows[0]["value"][1] not in ("NaN", "+Inf", "-Inf"):
                result[name] = float(rows[0]["value"][1])
    return result


def load_arguments(args: argparse.Namespace) -> None:
    if not 1 <= args.concurrency <= min(args.requests, 256) or args.requests > 10000:
        raise ValueError("Benchmark concurrency and request count are inconsistent")
    if not 5 <= args.repetitions <= 30 or not 1 <= args.warmups <= 30:
        raise ValueError("Use 5–30 repetitions and 1–30 warm-ups")
    if any(not 0 < rate <= 1000 for rate in args.rate) or len(set(args.rate)) != len(args.rate):
        raise ValueError("Open-loop rates must be unique and in (0, 1000]")


async def run(url: str, args: argparse.Namespace, topology: str) -> dict[str, Any]:
    token = client_token(args.credentials) if args.url else PRIMARY_ALIAS
    auth = {"authorization": f"Bearer {token}"}
    ops = args.ops_token_file
    default_ops = Path(".flagship/identity/metrics.token")
    if ops is None and args.url and await asyncio.to_thread(default_ops.is_file):
        ops = default_ops
    config_auth = (
        {"authorization": "Bearer " + ops.read_text(encoding="utf-8").strip()} if ops else {}
    )
    async with httpx.AsyncClient(base_url=url, trust_env=False, timeout=31) as http:
        response = await http.get("/v1/config", headers=config_auth)
        response.raise_for_status()
        mode = response.json()["model_mode"]
    stop = asyncio.Event()
    sampler = (
        asyncio.create_task(docker_samples(stop, args.docker_project))
        if args.docker_project
        else None
    )
    cells = []
    try:
        for spec in configurations(args.concurrency, args.rate):
            runs = []
            for _ in range(args.repetitions):
                async with httpx.AsyncClient(
                    base_url=url,
                    trust_env=False,
                    timeout=31,
                    headers=auth,
                    limits=httpx.Limits(max_connections=spec.concurrency),
                ) as http:
                    runs.append(await measure(http, spec, args.requests, args.warmups))
                await asyncio.sleep(0.15)
            load: Literal["closed_loop", "open_loop"] = (
                "closed_loop" if spec.arrival_rate is None else "open_loop"
            )
            cells.append(
                {
                    "workload": spec.name,
                    "load": load,
                    "concurrency": spec.concurrency,
                    "arrival_rate": spec.arrival_rate,
                    "repetitions": runs,
                    "spread": statistics_for(runs),
                }
            )
    finally:
        stop.set()
        samples = await sampler if sampler else {}
    resources = {
        role: {
            "samples": len(values),
            "cpu_pct_median": statistics.median(row["cpu_pct"] for row in values),
            "cpu_pct_max": max(row["cpu_pct"] for row in values),
            "memory_mib_max": max(row["memory_mib"] for row in values),
        }
        for role, values in samples.items()
    }
    if args.prometheus_url:
        await asyncio.sleep(5)
    return {
        "schema_version": 2,
        "environment": {
            **environment(),
            "logical_cpu_count": os.cpu_count(),
            "processor": args.hardware_label or platform.processor() or platform.machine(),
        },
        "model_mode": mode,
        "topology": topology,
        "requests_per_repetition": args.requests,
        "warmups_per_repetition": args.warmups,
        "resource_usage": resources,
        "compose_resource_samples": samples,
        "cumulative_service_profile": await prometheus_profile(args.prometheus_url),
        "cells": cells,
    }


def markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Harbor benchmark",
        "",
        f"Model **{report['model_mode']}**. Topology **{report['topology']}**.",
        "",
        "Values show repetition median [minimum–maximum]. "
        "Latency is rounded to whole milliseconds. Rates show one decimal place.",
        "Open-loop latency starts at scheduled arrival, including local queueing.",
        "",
        *(f"- {key} = {value}" for key, value in report["environment"].items()),
        "",
        "| Workload | Load | P50 ms | P95 ms | P99 ms | Requests/s | Error rate |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for cell in report["cells"]:
        load = (
            f"{cell['arrival_rate']:g}/s open"
            if cell["arrival_rate"]
            else f"{cell['concurrency']} closed"
        )
        values = []
        for key in ("p50_ms", "p95_ms", "p99_ms", "throughput_rps", "error_rate"):
            scale = 100 if key == "error_rate" else 1
            decimals = 0 if key.endswith("_ms") else 1
            sample = cell["spread"][key]
            values.append(
                f"{scale * sample['median']:.{decimals}f} "
                f"[{scale * sample['minimum']:.{decimals}f}–"
                f"{scale * sample['maximum']:.{decimals}f}]" + ("%" if scale == 100 else "")
            )
        lines.append("| " + " | ".join([cell["workload"], load, *values]) + " |")
    if report["resource_usage"]:
        lines.extend(
            [
                "",
                "## Compose resource samples",
                "",
                "| Service | Samples | Median CPU % | Peak CPU % | Peak MiB |",
                "| --- | ---: | ---: | ---: | ---: |",
            ]
        )
        for role, stats in sorted(report["resource_usage"].items()):
            lines.append(
                f"| {role} | {stats['samples']} | {stats['cpu_pct_median']:.0f} | "
                f"{stats['cpu_pct_max']:.0f} | {stats['memory_mib_max']:.0f} |"
            )
    if report["cumulative_service_profile"]:
        lines.extend(["", "## Cumulative metrics on the measured stack", ""])
        lines.extend(
            f"- {key} = {value:.3g}" for key, value in report["cumulative_service_profile"].items()
        )
    return "\n".join(lines) + "\n"


async def benchmark_cli(args: argparse.Namespace, settings: Settings) -> int:
    load_arguments(args)
    if args.url:
        topology = (
            "local client against the five-container Compose stack"
            if args.docker_project
            else "external gateway"
        )
        report = await run(args.url, args, topology)
    else:
        async with running(settings.model_copy(update={"mode": "demo"}), ephemeral=True) as live:
            report = await run(live.urls["gateway"], args, "five loopback listeners in one process")
    directory: Path = args.output
    write_json(directory / "benchmark.json", report)
    (directory / "benchmark.md").write_text(markdown(report), encoding="utf-8")
    print(f"Benchmark reports in {directory}")
    return int(any(run["errors"] for cell in report["cells"] for run in cell["repetitions"]))
