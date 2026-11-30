# Harbor V2 progress

Baseline `8f3767c`. Remediation branch `harbor-v2-remediation`.

| Milestone | Evidence |
| --- | --- |
| Baseline reproduction | Audit paraphrases reproduced at 4/16. Independent raw requests reproduced A2A lifecycle failure. Deadline and partial-failure tests failed under V1 behavior. |
| Wire and reliability | `d714b48` corrected task creation, plain-text continuation, deadline classification and ordinary branch failure isolation. |
| Security and grounding | `ad41bfd` added opaque identity, request-bound Ed25519 proofs, replay protection, secured Compose, scoped typed MCP and split-aware evaluation. |
| Benchmarks and coverage | `189ffbb` added repeated closed- and open-loop cells and coverage for release-tooling modules. After SQLite cursor serialization, the same 2,400-request sweep had zero errors, compared with 60 in the earlier run. |
| Documentation | `671a1f5` documented deployment, evaluation ownership, protocol scope, and eleven individual ADRs. |
| Provider validation | `6ded959` separated explicit model-driven comparisons from ordinary reads. The final local model smoke passed four scenarios. The earlier overly broad loop and ambiguous route are retained as historical evidence. |

## Current evidence

The final candidate passed 69 tests on Windows and 69 on Linux. All 18 gated modules met their thresholds. Offline development evaluation passed 173 of 173 on both platforms. Secured Compose and native loopback demos passed. The dependency audit covered 95 packages with zero reported advisories or skips.

- [Remediation matrix](docs/remediation.md)
- [Release delivery report](docs/delivery-v2.md)
- [Combined line and branch coverage](evaluations/reports/v2-core-coverage.md)
- [V2 development evaluation](evaluations/reports/v2-development/evaluation.md)
- [Local provider smoke](evaluations/reports/v2-provider-demo.json)
- [Secured Compose benchmark](benchmarks/reports/v2-compose/benchmark.md)
- [Repeated provider benchmark](benchmarks/reports/v2-provider-smoke/benchmark.md)
- [Success and failure traces](evaluations/reports/v2-traces.json)

## Final review candidate

The follow-up stabilized role-scoped MCP discovery and preserved the re-audit fixes and original evaluation cases. Both Windows and Linux passed 108 tests and every coverage gate. Development passed 173/173. The preserved 51-case validation suite scored 31/51 offline and 40/51 with local Qwen. All six real-model smoke scenarios passed. The release evidence and reproduction commands are in the [final review report](docs/final-review.md).

## Outstanding

- H1 requires an independently authored held-out dataset. The reviewer can run it outside the checkout while keeping row-level outcomes private. Tool selection and grounding remain below the model validation gates.
- Hosted GitHub Actions awaits approved publication.
- Production identity, cross-replica state and replay protection, remote data governance, and restoration remain outside the local reference deployment.
