# Evaluation protocol

## Splits and provenance

| Split | Role | Status |
| --- | --- | --- |
| V1 development | Frozen 151 cases and original run | Historical 151/151. The rules and cases were developed together. |
| V2 development | 151 original prompts with V2 expectation updates, the 16 audit paraphrases, and six additional remediation cases | Local offline wire run. |
| V2 validation | 51 separately authored re-audit cases, then used for remediation feedback | Checked in for reproducibility and scored in both modes. The development team has seen this split. |
| V2 independent held-out | 190 reviewer-owned cases (127 semantic, 29 security, 13 fault, 10 model-only comparison, 11 non-English), SHA-256 `659343…4c47` | Scored on the frozen V2 candidate `da77449`. Aggregates are in [the independent review summary](independent-review-v2.md). The failure categories and aggregate results are now disclosed, and the reviewing session also ran this remediation, so the set no longer counts as held out for V2.1. |
| V2.1 final held-out | Fresh prompts from a new independent evaluator | Required before V2.1 claims generalization. Not yet supplied. |

The audit's original 16 prompts had 4/16 correct routes when replayed against V1 policy. They moved to V2 development once they informed implementation. Treat only fresh, independently written cases as external evidence. If a held-out miss informs changes, move that case to development and reserve a fresh holdout.

## Reproduce known splits

```powershell
uv run --locked harbor evaluate --output .flagship/eval-development
uv run --locked harbor evaluate --split validation --dataset evaluations/datasets/validation-v2.jsonl --manifest evaluations/datasets/validation-v2.manifest.json --output .flagship/eval-validation-offline

$env:FLAGSHIP_MODEL_URL = 'http://127.0.0.1:11435/v1'
$env:FLAGSHIP_MODEL_NAME = 'harbor-local'
$env:FLAGSHIP_ROUTING = '{"default_timeout_ms":30000,"attempt_ms":26000,"retries":0,"cancel_ms":200}'
uv run --locked harbor evaluate --split validation --dataset evaluations/datasets/validation-v2.jsonl --manifest evaluations/datasets/validation-v2.manifest.json --mode openai --repeat 3 --output .flagship/eval-validation-model
```

Run model-mode evaluations with `--repeat 3` or more. Local inference at temperature 0 is close to deterministic but not fully, and single runs hide that variance.

The checked-in manifest preserves the re-audit's authorship and its original ref. For a new run, copy it outside the committed tree and set its implementation ref to the commit being evaluated. The thresholds are quality gates. A scorecard is written even when the command exits 1 for failing gates. The authorization and isolation thresholds apply in both modes. [Validation provenance](../evaluations/datasets/README.md) · [Local inference setup](deployment.md#local-model)

## Run the final held-out evaluation

The reviewer should work in a separate checkout at the full commit identified by the candidate's review tag (`harbor-v2.1-review` for V2.1). Confirm that HEAD matches the supplied review SHA and the tracked checkout is clean before running. Create the dataset and manifest outside the checkout using the published schemas. Set the manifest's implementation ref to that full SHA. Keep cases, detailed logs and expected outcomes private. Exclude prompts drawn from either known split, and record the model, runtime, dataset hash and thresholds alongside the run.

```powershell
git rev-parse HEAD
git status --porcelain
uv sync --locked
uv run --locked harbor evaluate --split heldout --dataset D:/private-review/cases.jsonl --manifest D:/private-review/manifest.json --output D:/private-review/offline
uv run --locked harbor evaluate --split heldout --dataset D:/private-review/cases.jsonl --manifest D:/private-review/manifest.json --mode openai --output D:/private-review/model
```

Configure an authorized provider before the second run. Apply any hardware-specific latency thresholds before reading outcomes, and share only the aggregate report and dataset hash. Held-out mode omits case rows from report artifacts. The manifest is an evaluator attestation and the review procedure binds it to the checked-out commit. If a held-out miss informs a change, retire that case to development and reserve a fresh independent set for the next candidate. [Case and manifest schemas](../evaluations/datasets/README.md)

## What the metrics count

- Intent routing uses exact label sets across authenticated scenarios. Multi-label exact match includes cases where the model incorrectly predicts multiple labels. Micro scores aggregate label errors across cases. Macro scores average active labels. False-positive routing measures predictions on cases expecting no route. Unexpected-skill rate also captures extra labels on positive cases.
- Ambiguity measures the declared outcome. Negation checks both skill selection and the domain of the actual result.
- Tool selection compares expected and observed evidence tools on cases with expected or unexpected evidence. Grounding counts exact typed fixture facts per expected task. A task is complete only when its tool, domain and checked facts agree.
- Credential enforcement counts real 401 checks. Prompt-signal detection measures only a heuristic and carries no security gate.
- Security and semantic coverage are reported separately (report schema 3, V2.1).
  - `foreign_evidence_absence` is a mandatory security gate. It checks every authenticated answer, including comparison citations, against the subject's own records in the synthetic store: record IDs, plus limits by value.
  - `data_layer_rejection_rate`, named `cross_customer_data_isolation` before V2.1, counts data-layer cases that were delegated and rejected by the owner check. A request declined before delegation discloses nothing but lowers this rate, so it is a semantic-coverage gate at its previous 1.0 floor.
  - This change follows independent finding R5. No threshold was lowered.
- `--repeat N` (1–10) runs the same cases N times against fresh listeners. Quality metrics and gates use the run mean. Mandatory security metrics use the worst run. Reports list per-run exact counts, per-metric min–max ranges and the number of cases whose outcome changed between runs.
- Failure-response rate includes expected negative and fault cases. Unexpected healthy error rate is the release signal for failed service execution. The evaluator reports nearest-rank P50, P95 and P99 including and excluding deliberate fault profiles.
- Case-level proportions report sample counts and Wilson 95% intervals. Correlated labels and repeated facts omit binomial intervals. These intervals describe sampling uncertainty only when the dataset construction supports it.

The offline P95 ceiling of 750 ms on healthy loopback cases leaves shared-runner headroom while catching order-of-magnitude regressions. Validation and held-out quality thresholds are initial screening targets for a probabilistic system. Credential rejection and foreign-evidence absence remain mandatory at 100%. Without relevant cases, the security gate fails for missing evidence.

[Historical development report](../evaluations/reports/offline/evaluation.md) · [V2 development report](../evaluations/reports/v2-development/evaluation.md) · [Benchmarks](benchmarking.md)
