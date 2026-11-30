import json
from pathlib import Path

import pytest

from flagship.cli import parser
from flagship.evaluation import DEFAULT_CASES, dataset_manifest, evaluate_cli, load_cases
from flagship.settings import Settings


async def test_external_runner_executes_wire_profiles_and_keeps_heldout_rows_private(
    tmp_path,
) -> None:
    dataset = tmp_path / "test-fixture.jsonl"
    source = [json.loads(line) for line in DEFAULT_CASES.read_text(encoding="utf-8").splitlines()]
    ids = {"v1-001", "v1-093", "v1-119", "v1-129", "v1-137", "v1-140", "v1-144", "v1-146", "v1-150"}
    selected = [row for row in source if row["id"] in ids]
    assert len(selected) == len(ids)
    dataset.write_text("".join(json.dumps(row) + "\n" for row in selected), encoding="utf-8")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "schema_version": 2,
                "split": "heldout",
                "author": "external fixture simulator",
                "implementation_ref": "frozen-test-build",
                "authored_independently": True,
            }
        ),
        encoding="utf-8",
    )
    thresholds = tmp_path / "gates.json"
    thresholds.write_text(
        json.dumps({"minimum": {"structured_output_validity": 1}, "max_healthy_p95_ms": 1000}),
        encoding="utf-8",
    )
    output = tmp_path / "evidence"
    args = parser().parse_args(
        [
            "evaluate",
            "--dataset",
            str(dataset),
            "--manifest",
            str(manifest),
            "--split",
            "heldout",
            "--thresholds",
            str(thresholds),
            "--output",
            str(output),
        ]
    )
    assert await evaluate_cli(args, Settings()) == 0
    data = json.loads((output / "evaluation.json").read_text())
    assert data["cases"] == len(ids) and data["passed"] == len(ids)
    assert data["split"] == "heldout" and "results" not in data
    assert data["metrics"]["data_layer_rejection_rate"]["sample_count"] == 1
    assert data["metrics"]["foreign_evidence_absence"]["value"] == 1
    assert "fixture simulator" not in (output / "evaluation.md").read_text(encoding="utf-8")
    assert 'split="heldout"' in (output / "evaluation.prom").read_text()


def test_dataset_requires_distinct_ids_and_external_provenance(tmp_path) -> None:
    invalid = tmp_path / "bad.jsonl"
    cases = load_cases(Path("evaluations/datasets/development-v2.jsonl"))
    invalid.write_text((cases[0].model_dump_json() + "\n") * 2, encoding="utf-8")
    with pytest.raises(ValueError, match="unique IDs"):
        load_cases(invalid)
    with pytest.raises(ValueError, match="provenance"):
        dataset_manifest("validation", None)
    with pytest.raises(ValueError, match="matching"):
        manifest = tmp_path / "manifest.json"
        manifest.write_text(
            json.dumps(
                {
                    "schema_version": 2,
                    "split": "validation",
                    "author": "sample author",
                    "implementation_ref": "review-commit",
                    "authored_independently": False,
                }
            ),
            encoding="utf-8",
        )
        dataset_manifest("validation", manifest)
