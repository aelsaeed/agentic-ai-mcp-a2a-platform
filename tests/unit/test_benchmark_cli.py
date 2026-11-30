import json
import sys

import httpx
import pytest

from flagship import benchmark, cli
from flagship.contracts import Answer


@pytest.mark.parametrize("rate", [None, 500])
async def test_closed_and_open_loop_collect_every_result(rate) -> None:
    received = 0

    def respond(request: httpx.Request) -> httpx.Response:
        nonlocal received
        received += 1
        details = {"correlation_id": "trace", "trace_id": "trace", "message": "ok"}
        if received == 2:
            return httpx.Response(503)
        body = Answer(status="ok", **details).model_dump()
        body["results"] = [
            {
                "skill": "balance",
                "agent": "accounts",
                "evidence": {
                    "tool": "get_account_balance",
                    "data": {
                        "account": {"account_id": "AC-1001", "kind": "checking", "currency": "USD"},
                        "available_cents": 125430,
                    },
                },
            }
        ]
        return httpx.Response(200, json=body)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(respond),
        base_url="http://127.0.0.1",
    ) as http:
        result = await benchmark.measure(http, benchmark.Configuration("single", 2, rate), 4, 1)
    assert received == 5 and result["requests"] == 4 and result["errors"] == 1
    assert result["error_rate"] == 0.25 and result["p99_ms"] >= result["p50_ms"]


def test_benchmark_summary_and_cli_validation(monkeypatch) -> None:
    monkeypatch.setattr(cli, "configure_logging", lambda: None)
    summary = benchmark.statistics_for(
        [
            dict.fromkeys(
                (
                    "p50_ms",
                    "p95_ms",
                    "p99_ms",
                    "throughput_rps",
                    "error_rate",
                    "dispatch_delay_p95_ms",
                ),
                n,
            )
            for n in range(1, 6)
        ]
    )
    assert summary["p95_ms"] == {"median": 3, "minimum": 1, "maximum": 5}
    summary["throughput_rps"] = {"median": 0.5, "minimum": 0.4, "maximum": 0.8}
    report = benchmark.markdown(
        {
            "model_mode": "openai",
            "topology": "loopback",
            "environment": {},
            "cells": [
                {"arrival_rate": None, "concurrency": 1, "workload": "multi", "spread": summary}
            ],
            "resource_usage": {},
            "cumulative_service_profile": {},
        }
    )
    assert "0.5 [0.4–0.8]" in report
    assert benchmark.memory_mib("1.5GiB / 4GiB") == 1536
    assert len(benchmark.configurations(16, [20, 50])) == 8
    for argv in (
        ["benchmark", "--requests", "2", "--concurrency", "10"],
        ["benchmark", "--repetitions", "2"],
        ["benchmark", "--rate", "0"],
        ["evaluate", "--split", "heldout"],
    ):
        monkeypatch.setattr(sys, "argv", ["harbor", *argv])
        assert cli.main() == 2


def test_cli_keys_and_public_demo_rejection(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(cli, "configure_logging", lambda: None)
    monkeypatch.setenv("FLAGSHIP_MODE", "demo")
    monkeypatch.setattr(sys, "argv", ["harbor", "serve", "gateway", "--host", "0.0.0.0"])
    assert cli.main() == 2
    root = tmp_path / "credentials"
    monkeypatch.setattr(sys, "argv", ["harbor", "keys", "--directory", str(root)])
    assert cli.main() == 0
    work = json.loads((root / "mcp.json").read_text())
    assert not work["outgoing"] and len(work["incoming"]) == 3


def test_cli_explains_rejections_without_echoing_values(tmp_path, monkeypatch, capsys) -> None:
    monkeypatch.setattr(cli, "configure_logging", lambda: None)
    monkeypatch.setattr(sys, "argv", ["harbor", "benchmark", "--repetitions", "2"])
    assert cli.main() == 2
    assert "repetitions" in capsys.readouterr().err
    monkeypatch.setenv("FLAGSHIP_ROUTING", '{"retries": 9, "secret": "payload-sentinel"}')
    monkeypatch.setattr(sys, "argv", ["harbor", "up", "--demo"])
    assert cli.main() == 2
    message = capsys.readouterr().err
    assert "retries" in message and "payload-sentinel" not in message
    monkeypatch.delenv("FLAGSHIP_ROUTING")
    secret = "-----BEGIN PRIVATE KEY-----payload-sentinel"
    document = {
        "role": "accounts",
        "outgoing": {"accounts:mcp": secret},
        "incoming": {"gateway:accounts": "unused"},
        "ops_digest": "a" * 64,
    }
    (tmp_path / "accounts.json").write_text(json.dumps(document))
    monkeypatch.setenv("FLAGSHIP_CREDENTIALS", str(tmp_path))
    monkeypatch.setattr(sys, "argv", ["harbor", "serve", "accounts"])
    assert cli.main() == 2
    message = capsys.readouterr().err
    assert "accounts:mcp" in message and "payload-sentinel" not in message
    document["outgoing"] = {"entry-sentinel": None}
    document["field-sentinel"] = secret
    (tmp_path / "accounts.json").write_text(json.dumps(document))
    assert cli.main() == 2
    message = capsys.readouterr().err
    assert "outgoing" in message and "sentinel" not in message
    try:
        int("payload-sentinel")
    except ValueError as error:
        assert "payload-sentinel" not in cli.safe_reason(error)
