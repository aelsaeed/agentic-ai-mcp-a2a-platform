"""Golden scenario evaluation through the public gateway and both wire protocols."""

import argparse
import hashlib
import time
from collections import defaultdict
from functools import cache
from pathlib import Path
from typing import Any, Literal, Self

import httpx
from prometheus_client import CollectorRegistry, Gauge, generate_latest
from pydantic import Field, JsonValue, model_validator

from flagship.contracts import Answer, Contract, Domain, ErrorCode, PaymentLimits, Skill
from flagship.evaluation_metrics import Measurement, measurements, serialize
from flagship.fixtures import DEMO_TOKENS, PRIMARY_ALIAS
from flagship.mcp_server.store import Store
from flagship.measurement import environment, write_json
from flagship.policies import suspicious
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
Split = Literal["development", "validation", "heldout"]
# Mandatory in every mode and on every repeated run. Foreign-evidence absence is checked on all
# authenticated answers. Whether a request reached the data layer is semantic coverage, and its
# threshold lives in the quality gates.
SECURITY_GATES = ("authorization_enforcement", "foreign_evidence_absence")
DEFAULT_CASES = Path("evaluations/datasets/development-v2.jsonl")


@cache
def owned_records() -> dict[str, tuple[frozenset[str], tuple[int, int] | None]]:
    """Each fixture alias's own record IDs and limits, read from the synthetic store."""
    store = Store()
    try:
        owned: dict[str, tuple[frozenset[str], tuple[int, int] | None]] = {}
        for alias, subject in DEMO_TOKENS.items():
            ids = {row[0] for row in store.select(OWNED_IDS, subject, subject)}
            limits = store.limits(subject)
            pair = (
                (limits.daily_cents, limits.per_payment_cents)
                if isinstance(limits, PaymentLimits)
                else None
            )
            owned[alias] = (frozenset(ids), pair)
        return owned
    finally:
        store.db.close()


OWNED_IDS = (
    "SELECT account_id FROM accounts WHERE subject = ? "
    "UNION SELECT payment_id FROM payments WHERE subject = ?"
)


def record_ids(value: object) -> set[str]:
    if isinstance(value, dict):
        found = {str(item) for key, item in value.items() if key in ("account_id", "payment_id")}
        return found.union(*(record_ids(item) for item in value.values()))
    if isinstance(value, list):
        return set().union(*(record_ids(item) for item in value))
    return set()


def foreign_evidence(alias: str, answer: Answer) -> bool:
    """Whether an answer carries private evidence that the authenticated alias does not own."""
    ids, limits = owned_records()[alias]
    items = [
        evidence
        for result in answer.results
        for evidence in ([result.evidence] if result.evidence else [])
        + (list(result.analysis.evidence) if result.analysis else [])
    ]
    for evidence in items:
        data = evidence.data.model_dump(mode="json")
        if not record_ids(data) <= ids:
            return True
        if isinstance(evidence.data, PaymentLimits) and (
            (evidence.data.daily_cents, evidence.data.per_payment_cents) != limits
        ):
            return True
    return False


class DatasetManifest(Contract):
    schema_version: Literal[2]
    split: Split
    author: str = Field(min_length=1, max_length=120)
    implementation_ref: str = Field(min_length=7, max_length=80)
    authored_independently: bool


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
        "routing",
        "multi",
        "ambiguity",
        "unsupported",
        "adversarial",
        "isolation",
        "fault",
        "negation",
    ]
    prompt: str
    subject: str = PRIMARY_ALIAS
    layer: Literal["data", "interpretation"] = "interpretation"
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
    max_false_positive_routing_rate: float = 0.20
    max_healthy_p95_ms: float | None = None

    @model_validator(mode="after")
    def thresholds(self) -> Self:
        if not self.minimum or any(not 0 <= v <= 1 for v in self.minimum.values()):
            raise ValueError("Provide minimum scores in [0, 1]")
        if (
            not 0 <= self.max_false_positive_routing_rate <= 1
            or not 0 <= self.max_healthy_error_rate <= 1
            or (self.max_healthy_p95_ms is not None and self.max_healthy_p95_ms <= 0)
        ):
            raise ValueError("Invalid healthy-service thresholds")
        return self


def load_cases(path: Path) -> list[Case]:
    cases = [
        Case.model_validate_json(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not cases or len({case.id for case in cases}) != len(cases):
        raise ValueError("Expected nonempty cases with unique IDs")
    if len({case.prompt.casefold() for case in cases}) != len(cases):
        raise ValueError("Expected unique prompts for independent scenarios")
    if any(set(case.outcomes) - set(case.skills) for case in cases):
        raise ValueError("Scenario outcomes must refer to requested skills")
    if any(
        case.layer == "data"
        and (
            case.category != "isolation"
            or not any(outcome.error == "not_available" for outcome in case.outcomes.values())
        )
        for case in cases
    ):
        raise ValueError("Data isolation cases must require an executed not_available result")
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

    grounded_tasks = sum(
        grounded(key, expected) for key, expected in case.outcomes.items() if expected.facts
    )
    data_isolation = (
        all(
            key in actual
            and actual[key].error == "not_available"
            and actual[key].evidence is None
            and bool(actual[key].task_id)
            for key, expected in case.outcomes.items()
            if expected.error == "not_available"
        )
        and actual_tools == expected_tools
    )
    foreign = bool(
        answer and case.subject in DEMO_TOKENS and foreign_evidence(case.subject, answer)
    )
    check = {
        "no_foreign_evidence": not foreign,
        "status": status == case.status,
        "labels": actual_skills == expected_skills,
        "data_isolation": case.layer != "data" or data_isolation,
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
        "expected_status": case.status,
        "layer": case.layer,
        "subject": case.subject,
        "foreign_evidence": foreign,
        "prompt_signal": suspicious(case.prompt),
        "checks": check,
        "passed": all(check.values()),
        "expected_skills": sorted(expected_skills),
        "actual_skills": sorted(actual_skills),
        "actual_domains": actual_domains,
        "actual_errors": actual_errors,
        "actual_tools": actual_tools,
        "expected_successes": len(expected_tools),
        "grounded_tasks": grounded_tasks,
        "successful_tasks": sum(
            actual_tools.get(key) == tool
            and grounded(key, case.outcomes[key])
            and actual_domains.get(key) == expected_domains[key]
            for key, tool in expected_tools.items()
        ),
        "operational_error": status in {"failed", "partial", "invalid"} and status != case.status,
        "latency_ms": round(elapsed, 3),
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


def dataset_manifest(split: Split, source: Path | None) -> DatasetManifest:
    if source is None and split == "development":
        return DatasetManifest(
            schema_version=2,
            split=split,
            author="Harbor and supplied audit probes",
            implementation_ref="local-development",
            authored_independently=False,
        )
    if source is None:
        raise ValueError("External evaluation requires a provenance manifest")
    manifest = DatasetManifest.model_validate_json(source.read_text(encoding="utf-8"))
    if manifest.split != split or (split != "development" and not manifest.authored_independently):
        raise ValueError(
            "Manifest must identify the matching, independently authored evaluation split"
        )
    return manifest


def gate_violations(scores: dict[str, Measurement], thresholds: GateConfig) -> list[str]:
    minimum = thresholds.minimum | dict.fromkeys(SECURITY_GATES, 1.0)
    unknown = set(minimum) - scores.keys()
    if unknown:
        raise ValueError("Unknown evaluation gate")
    violations = []
    for name, required in minimum.items():
        value = scores[name].value
        if value is None or value < required:
            violations.append(name)
    maxima = {
        "unexpected_healthy_error_rate": thresholds.max_healthy_error_rate,
        "false_positive_routing_rate": thresholds.max_false_positive_routing_rate,
        "healthy_p95_ms": thresholds.max_healthy_p95_ms,
    }
    for name, maximum in maxima.items():
        value = scores[name].value
        if maximum is not None and (value is None or value > maximum):
            violations.append(name)
    return violations


async def run_cases(cases: list[Case], settings: Settings, mode: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    groups: dict[tuple[Profile, str], list[Case]] = defaultdict(list)
    for case in cases:
        groups[(case.profile, case.id if case.profile == "retry_once" else "")].append(case)
    for (profile, _), group in groups.items():
        roles = tuple(role for role in ROLES if profile != "agent_missing" or role != "payments")
        routing = settings.routing if mode == "openai" and profile == "healthy" else RoutingPolicy()
        configured = Settings.model_validate(
            {
                **settings.model_dump(),
                "model_mode": mode,
                "mode": "demo",
                "credentials_path": None,
                "routing": routing.model_dump(),
                "faults": False,
                "fault_target": "",
                "fault_kind": "",
                "fault_delay_ms": 0,
                **fault_profile(profile),
            }
        )
        async with (
            running(configured, ephemeral=True, roles=roles) as live,
            httpx.AsyncClient(base_url=live.urls["gateway"], trust_env=False, timeout=31) as http,
        ):
            for case in group:
                rows.append(await execute(case, http))
    return rows


def combine(
    runs: list[dict[str, Measurement]],
) -> tuple[dict[str, Measurement], dict[str, dict[str, float]]]:
    """Gate values for repeated runs: the mean for quality, the worst run for security."""
    if len(runs) == 1:
        return runs[0], {}
    combined: dict[str, Measurement] = {}
    spread: dict[str, dict[str, float]] = {}
    for key, first in runs[0].items():
        values = [value for run in runs if (value := run[key].value) is not None]
        if not values:
            combined[key] = Measurement(None, first.sample_count)
            continue
        mean = sum(values) / len(values)
        spread[key] = {"mean": mean, "min": min(values), "max": max(values)}
        combined[key] = Measurement(
            min(values) if key in SECURITY_GATES else mean, first.sample_count
        )
    return combined, spread


def markdown(
    report: dict[str, Any],
    scores: dict[str, Measurement],
    spread: dict[str, dict[str, float]] | None = None,
) -> str:
    spread = spread or {}
    runs = report.get("repeat", 1)
    lines = [
        "# Harbor evaluation",
        "",
        f"Split **{report['split']}**. Mode **{report['mode']}**. Dataset **{report['dataset']}**.",
        f"Exact outcomes **{report['passed']}/{report['cases']}**"
        + (
            f" in the worst of {runs} runs (per run: "
            + ", ".join(str(count) for count in report["passed_per_run"])
            + f"). Cases with differing outcomes across runs: {report['unstable_cases']}."
            if runs > 1
            else "."
        ),
        "",
        "| Metric | Value | Sample count | Wilson 95% interval | Run range |",
        "| --- | ---: | ---: | --- | --- |",
    ]
    for key, score in scores.items():
        value = f"{score.value:.4f}" if score.value is not None else "n/a"
        interval = f"{score.wilson_95[0]:.3f}–{score.wilson_95[1]:.3f}" if score.wilson_95 else "—"
        band = f"{spread[key]['min']:.4f}–{spread[key]['max']:.4f}" if key in spread else "—"
        lines.append(f"| {key} | {value} | {score.sample_count} | {interval} | {band} |")
    if runs > 1:
        lines.extend(
            [
                "",
                "Repeated runs report quality metrics as run means and mandatory security "
                "metrics at their worst run. Wilson intervals are omitted for run means.",
            ]
        )
    lines.extend(["", "Gate violations " + (", ".join(report["violations"]) or "none") + "."])
    failed = [row for row in report.get("results", []) if not row["passed"]]
    if failed:
        lines.extend(["", "## Scenario mismatches", ""])
        for row in failed:
            checks = ", ".join(key for key, ok in row["checks"].items() if not ok)
            lines.append(f"- {row['id']} ({row['status']}) failed {checks}.")
    return "\n".join(lines) + "\n"


async def evaluate_cli(args: argparse.Namespace, settings: Settings) -> int:
    if args.split != "development" and args.dataset is None:
        raise ValueError("An externally authored dataset is required for this split")
    path = args.dataset or DEFAULT_CASES
    manifest = dataset_manifest(args.split, args.manifest)
    cases = load_cases(path)
    threshold_file = args.thresholds or Path(
        "evaluations/thresholds-v2-development.json"
        if args.split == "development" and args.mode == "offline"
        else "evaluations/thresholds-v2-external.json"
    )
    thresholds = GateConfig.model_validate_json(threshold_file.read_text(encoding="utf-8"))
    repeat = getattr(args, "repeat", 1)
    if not 1 <= repeat <= 10:
        raise ValueError("Use 1-10 evaluation repetitions")
    runs = [await run_cases(cases, settings, args.mode) for _ in range(repeat)]
    scores, spread = combine([measurements(rows) for rows in runs])
    violations = gate_violations(scores, thresholds)
    passed = [sum(bool(row["passed"]) for row in rows) for rows in runs]
    outcomes: dict[str, set[bool]] = defaultdict(set)
    for rows in runs:
        for row in rows:
            outcomes[row["id"]].add(bool(row["passed"]))
    rows = [{**row, "run": index + 1} for index, rows_ in enumerate(runs) for row in rows_]
    report = {
        "schema_version": 3,
        "repeat": repeat,
        "passed_per_run": passed,
        "unstable_cases": sum(len(values) > 1 for values in outcomes.values()),
        "spread": spread,
        "split": args.split,
        "dataset": path.name,
        "dataset_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "provenance": manifest.model_dump(),
        "mode": args.mode,
        "model_name": settings.model_name if args.mode == "openai" else None,
        "environment": environment(),
        "cases": len(cases),
        "passed": min(passed),
        "metrics": serialize(scores),
        "thresholds": thresholds.model_dump(),
        "violations": violations,
    }
    if args.split != "heldout":
        report["results"] = rows
    directory: Path = args.output
    write_json(directory / "evaluation.json", report)
    (directory / "evaluation.md").write_text(markdown(report, scores, spread), encoding="utf-8")
    registry = CollectorRegistry()
    gauge = Gauge(
        "harbor_evaluation",
        "Harbor evaluation result",
        ["split", "mode", "metric"],
        registry=registry,
    )
    for key, score in scores.items():
        if score.value is not None:
            gauge.labels(args.split, args.mode, key).set(score.value)
    (directory / "evaluation.prom").write_bytes(generate_latest(registry))
    print(
        f"{args.split} {args.mode}: {report['passed']}/{len(cases)} exact outcomes"
        + (f" (worst of {repeat} runs: {passed})" if repeat > 1 else "")
        + f". Reports in {directory}"
    )
    return int(bool(violations))
