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

## Outstanding

- Independent reviewers own fresh validation and held-out prompts. The evaluator and schemas are ready. Archived V1 and V2 development results do not establish generalization.
- Hosted Actions awaits approved publication. Local verification covers Windows and Linux, secured Compose, style, types, tests, evaluation, and supply-chain scans.
- Production identity, cross-replica state and replay protection, remote data governance, and restoration remain outside the local reference deployment.
