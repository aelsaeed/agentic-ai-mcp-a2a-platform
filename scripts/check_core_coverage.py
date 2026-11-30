"""Check line and branch coverage for the core security and protocol boundaries."""

import argparse
import json
from pathlib import Path

CORE = (
    "orchestrator/app.py",
    "orchestrator/engine.py",
    "security.py",
    "policies.py",
    "http.py",
    "agents/app.py",
    "agents/tasks.py",
    "protocols/a2a.py",
    "protocols/mcp.py",
    "mcp_server/app.py",
    "mcp_server/store.py",
    "model_providers.py",
)
GATES = dict.fromkeys(CORE, 85) | {
    "agents/reasoning.py": 80,
    "agents/text.py": 85,
    "evaluation.py": 85,
    "evaluation_metrics.py": 85,
    "observability.py": 80,
    "benchmark.py": 75,
    "cli.py": 75,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    files = json.loads(args.report.read_text(encoding="utf-8"))["files"]
    coverage = {
        key.replace("\\", "/").removeprefix("src/flagship/"): value["summary"]["percent_covered"]
        for key, value in files.items()
    }
    lines = [
        "# Core test coverage",
        "",
        "Combined line and branch coverage. Original core gates remain 85%.",
        "",
        "| Module | Coverage | Gate |",
        "| --- | ---: | ---: |",
    ]
    failed = []
    for module, minimum in GATES.items():
        score = coverage.get(module, 0)
        lines.append(f"| `{module}` | {score:.2f}% | {minimum}% |")
        if score < minimum:
            failed.append(module)
    report = "\n".join(lines) + "\n"
    print(report, end="")
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
    if failed:
        print("Below the coverage gate: " + ", ".join(failed))
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
