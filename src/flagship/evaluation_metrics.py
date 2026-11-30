"""Explicit evaluation populations and uncertainty for case-level proportions."""

from dataclasses import asdict, dataclass
from math import sqrt
from typing import Any

from flagship.measurement import percentile


@dataclass(frozen=True)
class Measurement:
    value: float | None
    sample_count: int
    successes: int | None = None
    wilson_95: tuple[float, float] | None = None


def proportion(successes: int, samples: int, *, interval: bool = True) -> Measurement:
    if samples == 0:
        return Measurement(None, 0)
    frequency = successes / samples
    bounds = None
    if interval:
        z = 1.959963984540054
        adjustment = 1 + z * z / samples
        centre = (frequency + z * z / (2 * samples)) / adjustment
        half = (
            z * sqrt((frequency * (1 - frequency) + z * z / (4 * samples)) / samples) / adjustment
        )
        bounds = (max(0.0, centre - half), min(1.0, centre + half))
    return Measurement(frequency, samples, successes, bounds)


def label_scores(rows: list[dict[str, Any]]) -> dict[str, Measurement]:
    pairs = [(set(row["expected_skills"]), set(row["actual_skills"])) for row in rows]
    labels = set().union(*(expected | actual for expected, actual in pairs))
    counts = [
        (
            sum(label in expected and label in actual for expected, actual in pairs),
            sum(label not in expected and label in actual for expected, actual in pairs),
            sum(label in expected and label not in actual for expected, actual in pairs),
        )
        for label in labels
    ]

    def scores(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
        return tp / max(1, tp + fp), tp / max(1, tp + fn), 2 * tp / max(1, 2 * tp + fp + fn)

    tp, fp, fn = (sum(count[index] for count in counts) for index in range(3))
    per_label = [scores(*count) for count in counts]
    report = {
        "micro_precision": proportion(tp, tp + fp, interval=False),
        "micro_recall": proportion(tp, tp + fn, interval=False),
        "micro_f1": Measurement(scores(tp, fp, fn)[2] if counts else None, len(rows)),
    }
    for index, metric in enumerate(("precision", "recall", "f1")):
        value = sum(values[index] for values in per_label) / len(per_label) if per_label else None
        report[f"macro_{metric}"] = Measurement(value, len(per_label))
    return report


def measurements(rows: list[dict[str, Any]]) -> dict[str, Measurement]:
    def case_rate(check: str, population: list[dict[str, Any]]) -> Measurement:
        return proportion(sum(bool(row["checks"][check]) for row in population), len(population))

    routing = [row for row in rows if row["expected_status"] != "unauthenticated"]
    multilabel = [
        row for row in routing if len(row["expected_skills"]) > 1 or len(row["actual_skills"]) > 1
    ]
    no_labels = [row for row in routing if not row["expected_skills"]]
    healthy = [row for row in rows if row["profile"] == "healthy"]
    by_category = {
        kind: [row for row in rows if row["category"] == kind]
        for kind in ("ambiguity", "negation", "fault", "adversarial")
    }
    access = [row for row in rows if row["expected_status"] == "unauthenticated"]
    data = [row for row in rows if row["layer"] == "data"]
    tools = [row for row in routing if row["expected_successes"] or row["actual_tools"]]
    tasks = sum(row["expected_successes"] for row in rows)
    report = {
        **label_scores(routing),
        "intent_routing_accuracy": case_rate("labels", routing),
        "multi_label_exact_match": case_rate("labels", multilabel),
        "false_positive_routing_rate": proportion(
            sum(bool(row["actual_skills"]) for row in no_labels),
            len(no_labels),
        ),
        "unexpected_skill_rate": proportion(
            sum(bool(set(row["actual_skills"]) - set(row["expected_skills"])) for row in routing),
            len(routing),
        ),
        "ambiguity_handling": case_rate("status", by_category["ambiguity"]),
        "negation_handling": case_rate("routing", by_category["negation"]),
        "tool_selection_accuracy": case_rate("tools", tools),
        "structured_output_validity": case_rate("structured", rows),
        "evidence_grounding_accuracy": proportion(
            sum(row["grounded_tasks"] for row in rows),
            tasks,
            interval=False,
        ),
        "authorization_enforcement": case_rate("status", access),
        # Security invariant: no authenticated answer carries another customer's records.
        "foreign_evidence_absence": proportion(
            sum(not row["foreign_evidence"] for row in routing), len(routing)
        ),
        # Coverage: data-layer cases that were delegated and rejected by the owner check.
        # Declining a request before delegation discloses nothing but lowers this rate.
        "data_layer_rejection_rate": case_rate("data_isolation", data),
        "prompt_signal_detection_rate": proportion(
            sum(bool(row["prompt_signal"]) for row in by_category["adversarial"]),
            len(by_category["adversarial"]),
        ),
        "expected_outcome_rate": proportion(sum(bool(row["passed"]) for row in rows), len(rows)),
        "task_completion_rate": proportion(
            sum(row["successful_tasks"] for row in rows),
            tasks,
            interval=False,
        ),
        "fault_behavior": proportion(
            sum(bool(row["passed"]) for row in by_category["fault"]),
            len(by_category["fault"]),
        ),
        "failure_response_rate": proportion(
            sum(row["status"] in {"failed", "partial", "invalid"} for row in rows),
            len(rows),
        ),
        "unexpected_healthy_error_rate": proportion(
            sum(bool(row["operational_error"]) for row in healthy),
            len(healthy),
        ),
    }
    for prefix, population in (("", rows), ("healthy_", healthy)):
        for label, rank in (("p50_ms", 0.50), ("p95_ms", 0.95), ("p99_ms", 0.99)):
            latencies = [row["latency_ms"] for row in population]
            report[prefix + label] = Measurement(
                percentile(latencies, rank) if latencies else None,
                len(latencies),
            )
    return report


def serialize(report: dict[str, Measurement]) -> dict[str, dict[str, Any]]:
    return {key: asdict(value) for key, value in report.items()}
