"""Classify evaluation mismatches into routing, tool, argument, execution and aggregation causes.

Usage: uv run --locked python scripts/failure_taxonomy.py <evaluation.json> [...]
Each report must include case rows (development or validation split). Held-out reports omit them.
"""

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

CAUSES = (
    "semantic_routing",
    "tool_selection",
    "tool_arguments",
    "required_tool_not_executed",
    "incomplete_evidence",
    "response_aggregation",
    "other",
)


def cause(row: dict[str, Any]) -> str | None:
    """The first failing layer, from interpretation down to the aggregate answer."""
    if row["passed"]:
        return None
    checks = row["checks"]
    if not checks["labels"]:
        return "semantic_routing"
    expected = row["expected_successes"]
    if not checks["tools"]:
        # The plan was right. A different tool ran, or the right one did not run at all.
        executed = set(row["actual_tools"])
        if expected and not executed:
            return "required_tool_not_executed"
        return "tool_selection"
    if not checks["grounded"]:
        # Right tool, wrong record or topic: the arguments were bound to the wrong target.
        return "tool_arguments" if row["grounded_tasks"] else "incomplete_evidence"
    if not checks["errors"] or not checks["attempts"]:
        return "required_tool_not_executed"
    if not checks["status"]:
        return "response_aggregation"
    return "other"


def summarize(path: Path) -> dict[str, Any]:
    report = json.loads(path.read_text(encoding="utf-8"))
    rows = report.get("results")
    if rows is None:
        raise ValueError("Report has no case rows. Held-out reports cannot be classified.")
    counts = Counter(cause(row) for row in rows if not row["passed"])
    runs = report.get("repeat", 1)
    return {
        "report": str(path),
        "mode": report["mode"],
        "runs": runs,
        "case_results": len(rows),
        "mismatches": sum(counts.values()),
        "causes": {key: counts.get(key, 0) for key in CAUSES},
        "unsupported_ok_answers": sum(
            row["status"] == "ok" and not row["checks"]["grounded"] for row in rows
        ),
        "foreign_evidence": sum(bool(row.get("foreign_evidence")) for row in rows),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", nargs="+", type=Path)
    for path in parser.parse_args().reports:
        print(json.dumps(summarize(path)))


if __name__ == "__main__":
    main()
