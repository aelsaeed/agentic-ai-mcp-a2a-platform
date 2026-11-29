# Evaluation protocol

## Splits and provenance

| Split | Role | Status |
| --- | --- | --- |
| V1 development | Frozen 151 cases and original run | Historical 151/151. The rules and cases were developed together. |
| V2 development | 151 original prompts with V2 expectation updates, the 16 audit paraphrases, and six additional remediation cases | Local offline wire run. |
| Validation | Externally authored prompts available for remediation feedback | Awaiting an independently authored dataset. |
| Held-out | Externally owned prompts withheld from implementation | Runner and schema are verified. Final prompts and score belong to the independent evaluator. |

The audit's original 16 prompts had 4/16 correct routes when replayed against V1 policy. They moved to V2 development once they informed implementation. Treat only fresh, independently written cases as external evidence. If a held-out miss informs changes, move that case to development and reserve a fresh holdout.

```sh
uv run --locked harbor evaluate --output .flagship/eval-development
uv run --locked harbor evaluate --split validation --dataset /external/validation.jsonl --manifest /external/validation-manifest.json --output .flagship/eval-validation
uv run --locked harbor evaluate --split heldout --dataset /external/heldout.jsonl --manifest /external/heldout-manifest.json --output /external/evidence
```

Use Windows absolute paths in PowerShell as appropriate. The holder should run the third command against a clean frozen commit, keep case text private, and share the aggregate report and dataset hash. Set `--mode openai` for provider-backed evaluation and record model configuration. Use workload-appropriate `--thresholds` established before the run. [External dataset instructions and schemas](../evaluations/datasets/README.md)

## What the metrics count

- Intent routing uses exact label sets across authenticated scenarios. Multi-label exact match includes cases where the model incorrectly predicts multiple labels. Micro scores aggregate label errors across cases. Macro scores average active labels. False-positive routing measures predictions on cases expecting no route. Unexpected-skill rate also captures extra labels on positive cases.
- Ambiguity measures the declared outcome. Negation checks both skill selection and the domain of the actual result.
- Tool selection compares expected and observed evidence tools on cases with expected or unexpected evidence. Grounding counts exact typed fixture facts per expected task. A task is complete only when its tool, domain and checked facts agree.
- Credential enforcement counts real 401 checks. Data-layer isolation requires a delegated task ID, a scoped tool rejection and no unauthorized evidence. Prompt-signal detection measures only a heuristic and carries no security gate.
- Failure-response rate includes expected negative and fault cases. Unexpected healthy error rate is the release signal for failed service execution. The evaluator reports nearest-rank P50, P95 and P99 including and excluding deliberate fault profiles.
- Case-level proportions report sample counts and Wilson 95% intervals. Correlated labels and repeated facts omit binomial intervals. These intervals describe sampling uncertainty only when the dataset construction supports it.

The offline P95 ceiling of 750 ms on healthy loopback cases leaves shared-runner headroom while catching order-of-magnitude regressions. External quality thresholds are initial screening targets for a probabilistic system. Credential rejection and data-layer ownership remain mandatory at 100%. Without relevant cases, the security gate fails for missing evidence.

[Historical development report](../evaluations/reports/offline/evaluation.md) · [V2 development report](../evaluations/reports/v2-development/evaluation.md) · [Benchmarks](benchmarking.md)
