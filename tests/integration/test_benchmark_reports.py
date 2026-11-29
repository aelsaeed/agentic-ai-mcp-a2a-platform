import asyncio
import json

from flagship.benchmark import benchmark_cli, docker_samples, prometheus_profile
from flagship.cli import parser
from flagship.settings import Settings


async def test_benchmark_writes_repeated_wire_results(tmp_path) -> None:
    args = parser().parse_args(
        [
            "benchmark",
            "--requests",
            "2",
            "--concurrency",
            "1",
            "--repetitions",
            "5",
            "--warmups",
            "1",
            "--rate",
            "100",
            "--output",
            str(tmp_path),
        ]
    )
    assert await benchmark_cli(args, Settings()) == 0
    report = json.loads((tmp_path / "benchmark.json").read_text())
    assert {cell["load"] for cell in report["cells"]} == {"open_loop", "closed_loop"}
    assert all(len(cell["repetitions"]) == 5 for cell in report["cells"])
    assert "100/s open" in (tmp_path / "benchmark.md").read_text(encoding="utf-8")


async def test_resource_sampler_and_cumulative_profile(monkeypatch) -> None:
    stop = asyncio.Event()

    async def docker(*args: str) -> str:
        if args[0] == "compose":
            return "one-id\n"
        stop.set()
        return json.dumps(
            {"Name": "flagship-mcp-1", "CPUPerc": "23.5%", "MemUsage": "71MiB / 1GiB"}
        )

    monkeypatch.setattr("flagship.benchmark.docker", docker)
    assert await docker_samples(stop, "flagship") == {"mcp": [{"cpu_pct": 23.5, "memory_mib": 71}]}
    assert await prometheus_profile(None) == {}
