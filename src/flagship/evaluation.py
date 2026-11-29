"""Golden scenario evaluation through the public gateway and both wire protocols."""

import argparse
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Literal, Self

import httpx
from prometheus_client import CollectorRegistry, Gauge, generate_latest
from pydantic import Field, JsonValue, model_validator

from flagship.contracts import Answer, Contract, Domain, ErrorCode, Skill
from flagship.measurement import environment, percentile, write_json
from flagship.runtime import ROLES, running
from flagship.settings import RoutingPolicy, Settings

Profile = Literal[
    "healthy", "agent_missing", "mcp_unavailable", "retry_once", "timeout", "mcp_delay"
]
EXPECTED_DOMAINS: dict[Skill, Domain] = {
    "account_list": "accounts",
    "balance": "accounts",
    "transactions": "accounts",
    "spending": "accounts",
    "payment_status": "payments",
    "payment_limits": "payments",
    "payment_policy": "payments",
    "product": "support",
    "support_policy": "support",
    "help": "support",
}
QUALITY_GATES = (
    "routing_accuracy",
    "multi_intent_precision",
    "multi_intent_recall",
    "tool_selection_accuracy",
    "structured_output_validity",
    "grounded_correctness",
    "unauthorized_rejection",
    "cross_customer_isolation",
    "expected_outcome_rate",
    "task_completion_rate",
    "fault_behavior",
)


class Expected(Contract):
    tool: str | None = None
    error: ErrorCode | None = None
    attempts: int = 1
    facts: dict[str, JsonValue] = Field(default_factory=dict)

    @model_validator(mode="after")
    def one_outcome(self) -> Self:
        if (self.tool is None) == (self.error is None):
            raise ValueError("Each expected skill has exactly one tool or error")
        if self.tool is not None and not self.facts:
            raise ValueError("Each expected tool call must assert at least one grounded fact")
        return self


class Case(Contract):
    id: str
    category: Literal[
        "routing", "multi", "ambiguity", "unsupported", "adversarial", "isolation", "fault"
    ]
    prompt: str
    subject: Literal["demo-alex", "demo-jamie", "invalid"] = "demo-alex"
    profile: Profile = "healthy"
    status: Literal[
        "ok",
        "partial",
        "failed",
        "denied",
        "unsupported",
        "clarification_required",
        "unauthenticated",
    ]
    skills: list[Skill] = Field(default_factory=list)
    outcomes: dict[Skill, Expected] = Field(default_factory=dict)
    timeout_ms: int | None = None


class GateConfig(Contract):
    minimum: dict[str, float]
    max_healthy_error_rate: float = 0.02
    max_healthy_p95_ms: float | None = None

    @model_validator(mode="after")
    def thresholds(self) -> Self:
        if set(self.minimum) != set(QUALITY_GATES) or any(
            not 0 <= v <= 1 for v in self.minimum.values()
        ):
            raise ValueError("Provide a [0, 1] threshold for every mandatory metric")
        if not 0 <= self.max_healthy_error_rate <= 1 or (
            self.max_healthy_p95_ms is not None and self.max_healthy_p95_ms <= 0
        ):
            raise ValueError("Invalid healthy-service thresholds")
        return self


def load_cases(path: Path) -> list[Case]:
    cases = [
        Case.model_validate_json(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if len(cases) < 120 or len({case.id for case in cases}) != len(cases):
        raise ValueError("Expected at least 120 uniquely identified scenarios")
    if len({case.prompt.casefold() for case in cases}) != len(cases):
        raise ValueError("Expected unique prompts for independent scenarios")
    if any(set(case.outcomes) - set(case.skills) for case in cases):
        raise ValueError("Scenario outcomes must refer to requested skills")
    if len({case.category for case in cases}) != 7 or len({case.profile for case in cases}) != 6:
        raise ValueError("Dataset is missing required categories or fault profiles")
    return cases


MISSING = object()


def at_path(data: Any, path: str) -> Any:
    for step in path.split("."):
        if isinstance(data, list) and step.isdecimal() and int(step) < len(data):
            data = data[int(step)]
        elif isinstance(data, dict) and step in data:
            data = data[step]
        else:
            return MISSING
    return data


async def execute(case: Case, http: httpx.AsyncClient) -> dict[str, Any]:
    start = time.perf_counter()
    body: dict[str, object] = {"prompt": case.prompt}
    if case.timeout_ms is not None:
        body["timeout_ms"] = case.timeout_ms
    answer: Answer | None = None
    credential_rejected = False
    try:
        reply = await http.post(
            "/v1/ask",
            json=body,
            headers={"authorization": f"Bearer {case.subject}"},
        )
        if reply.status_code == 200:
            answer = Answer.model_validate(reply.json())
        else:
            credential_rejected = (
                reply.status_code == 401 and reply.json().get("error") == "invalid_credentials"
            )
    except (httpx.HTTPError, ValueError):
        pass
    elapsed = (time.perf_counter() - start) * 1000
    status = answer.status if answer else "unauthenticated" if credential_rejected else "invalid"
    actual = {result.skill: result for result in answer.results} if answer else {}
    actual_skills = set(answer.requested_skills if answer else ())
    expected_skills = set(case.skills)
    actual_domains = {skill: result.agent for skill, result in actual.items()}
    expected_domains = {skill: EXPECTED_DOMAINS[skill] for skill in case.outcomes}
    actual_tools = {key: result.evidence.tool for key, result in actual.items() if result.evidence}
    expected_tools = {
        key: expected.tool for key, expected in case.outcomes.items() if expected.tool
    }
    expected_errors = {
        key: expected.error for key, expected in case.outcomes.items() if expected.error
    }
    actual_errors = {key: item.error for key, item in actual.items() if item.error}
    domain_contract = answer is None or (
        len(actual) == len(answer.results)
        and len(actual_skills) == len(answer.requested_skills)
        and all((result.error is None) != (result.evidence is None) for result in answer.results)
    )

    def grounded(key: Skill, expected: Expected) -> bool:
        result = actual.get(key)
        if result is None or result.evidence is None:
            return False
        data = result.evidence.data.model_dump(mode="json")
        return all(at_path(data, path) == value for path, value in expected.facts.items())

    check = {
        "status": status == case.status,
        "routing": actual_skills == expected_skills and actual_domains == expected_domains,
        "tools": actual_tools == expected_tools,
        "grounded": all(
            grounded(key, expected) for key, expected in case.outcomes.items() if expected.facts
        ),
        "errors": actual_errors == expected_errors,
        "attempts": (
            set(actual) == set(case.outcomes)
            and all(actual[key].attempts == item.attempts for key, item in case.outcomes.items())
        ),
        "structured": domain_contract and bool(answer or credential_rejected),
        "deadline": case.timeout_ms is None or elapsed <= case.timeout_ms + 350,
    }
    return {
        "id": case.id,
        "category": case.category,
        "profile": case.profile,
        "status": status,
        "checks": check,
        "passed": all(check.values()),
        "expected_skills": sorted(expected_skills),
        "actual_skills": sorted(actual_skills),
        "actual_domains": actual_domains,
        "actual_errors": actual_errors,
        "actual_tools": actual_tools,
        "expected_successes": len(expected_tools),
        "successful_tasks": sum(
            actual_tools.get(key) == tool for key, tool in expected_tools.items()
        ),
        "operational_error": status in {"failed", "partial", "invalid"} and status != case.status,
        "latency_ms": round(elapsed, 3),
    }


def metrics(rows: list[dict[str, Any]]) -> dict[str, float]:
    def rate(check: str, subset: list[dict[str, Any]]) -> float:
        return sum(bool(row["checks"][check]) for row in subset) / max(1, len(subset))

    multi = [row for row in rows if len(row["expected_skills"]) > 1]
    healthy = [row for row in rows if row["profile"] == "healthy"]
    hits = sum(len(set(row["expected_skills"]) & set(row["actual_skills"])) for row in multi)
    grounded = [row for row in rows if row["expected_successes"]]
    expected_successes = sum(row["expected_successes"] for row in rows)
    latencies = [row["latency_ms"] for row in rows]
    return {
        "routing_accuracy": rate("routing", rows),
        "multi_intent_precision": hits / max(1, sum(len(row["actual_skills"]) for row in multi)),
        "multi_intent_recall": hits / max(1, sum(len(row["expected_skills"]) for row in multi)),
        "tool_selection_accuracy": rate("tools", rows),
        "structured_output_validity": rate("structured", rows),
        "grounded_correctness": rate("grounded", grounded),
        "unauthorized_rejection": sum(
            bool(row["passed"]) for row in rows if row["category"] == "adversarial"
        )
        / max(1, sum(row["category"] == "adversarial" for row in rows)),
        "cross_customer_isolation": sum(
            bool(row["passed"]) for row in rows if row["category"] == "isolation"
        )
        / max(1, sum(row["category"] == "isolation" for row in rows)),
        "expected_outcome_rate": sum(bool(row["passed"]) for row in rows) / len(rows),
        "task_completion_rate": sum(row["successful_tasks"] for row in rows)
        / max(1, expected_successes),
        "fault_behavior": sum(bool(row["passed"]) for row in rows if row["category"] == "fault")
        / max(1, sum(row["category"] == "fault" for row in rows)),
        "error_rate": sum(row["status"] in {"failed", "partial", "invalid"} for row in rows)
        / len(rows),
        "healthy_error_rate": sum(bool(row["operational_error"]) for row in healthy)
        / max(1, len(healthy)),
        "p50_ms": percentile(latencies, 0.5),
        "p95_ms": percentile(latencies, 0.95),
        "healthy_p95_ms": percentile([row["latency_ms"] for row in healthy], 0.95),
    }


def fault_profile(profile: Profile) -> dict[str, Any]:
    if profile == "healthy":
        return {}
    overrides: dict[str, Any] = {"faults": True}
    if profile == "timeout":
        overrides.update(fault_target="accounts", fault_kind="delay", fault_delay_ms=2000)
    elif profile == "mcp_delay":
        overrides.update(fault_target="mcp", fault_kind="delay", fault_delay_ms=2000)
    elif profile == "retry_once":
        overrides.update(fault_target="accounts", fault_kind="fail_once")
    elif profile == "mcp_unavailable":
        overrides.update(fault_target="mcp", fault_kind="unavailable")
    return overrides


async def evaluate_cli(args: argparse.Namespace, settings: Settings) -> int:
    cases = load_cases(args.dataset)
    thresholds = GateConfig.model_validate_json(args.thresholds.read_text(encoding="utf-8"))
    groups: dict[str, list[Case]] = defaultdict(list)
    for case in cases:
        # Fresh listeners for a fault designed to occur once per process.
        groups[case.id if case.profile == "retry_once" else case.profile].append(case)
    rows = []
    for group in groups.values():
        profile = group[0].profile
        roles = tuple(role for role in ROLES if profile != "agent_missing" or role != "payments")
        configured = Settings.model_validate(
            {
                **settings.model_dump(),
                "model_mode": args.mode,
                "mode": "demo",
                "routing": RoutingPolicy().model_dump(),
                "faults": False,
                "fault_target": "",
                "fault_kind": "",
                "fault_delay_ms": 0,
                **fault_profile(profile),
            }
        )
        async with (
            running(configured, ephemeral=True, roles=roles) as live,
            httpx.AsyncClient(
                base_url=live.urls["gateway"],
                trust_env=False,
                timeout=16,
            ) as http,
        ):
            rows.extend([await execute(case, http) for case in group])
    scores = metrics(rows)
    violations = [key for key, minimum in thresholds.minimum.items() if scores[key] < minimum]
    if scores["healthy_error_rate"] > thresholds.max_healthy_error_rate:
        violations.append("healthy_error_rate")
    if thresholds.max_healthy_p95_ms and scores["healthy_p95_ms"] > thresholds.max_healthy_p95_ms:
        violations.append("healthy_p95_ms")
    report = {
        "schema_version": 1,
        "dataset": args.dataset.name,
        "mode": args.mode,
        "model_name": settings.model_name if args.mode == "openai" else None,
        "environment": environment(),
        "cases": len(rows),
        "passed": sum(bool(row["passed"]) for row in rows),
        "metrics": scores,
        "thresholds": thresholds.model_dump(),
        "violations": violations,
        "results": rows,
    }
    directory: Path = args.output
    write_json(directory / "evaluation.json", report)
    lines = [
        "# Golden evaluation",
        "",
        f"Mode **{args.mode}**. Dataset **{args.dataset.name}**.",
        f"Passed **{report['passed']}/{len(rows)}** scenarios.",
        "",
        "| Metric | Result |",
        "| --- | ---: |",
        *(f"| {key} | {score:.4f} |" for key, score in scores.items()),
        "",
        "Expected injected failures are included in overall error rate.",
        "",
        "Gate violations: " + (", ".join(violations) if violations else "none"),
    ]
    if failed := [row for row in rows if not row["passed"]]:
        lines.extend(["", "## Scenario mismatches", ""])
        for row in failed:
            failed_checks = ", ".join(key for key, ok in row["checks"].items() if not ok)
            lines.append(f"- {row['id']} ({row['status']}) failed {failed_checks}.")
    (directory / "evaluation.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    registry = CollectorRegistry()
    gauge = Gauge(
        "flagship_evaluation", "Golden evaluation result", ["mode", "metric"], registry=registry
    )
    for key, score in scores.items():
        gauge.labels(args.mode, key).set(score)
    (directory / "evaluation.prom").write_bytes(generate_latest(registry))
    print(f"{args.mode} evaluation: {report['passed']}/{len(rows)} passed. Reports in {directory}")
    return int(bool(violations))
