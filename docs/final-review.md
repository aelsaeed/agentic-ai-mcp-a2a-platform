# Harbor final review candidate

Branch `harbor-v2-remediation`. The verified implementation is `ac32b96221be686e9805007cb4edbeb2ad82507a`. The local `harbor-v2-review` tag selects the review snapshot and evidence. [Remediation matrix](remediation.md) · [Initial V2 delivery](delivery-v2.md)

## Implementation

Harbor retains the REST gateway, three A2A agents and secured read-only MCP service. Offline mode is the reproducible baseline. The optional model router emits validated intent, exclusion and clarification decisions. Explicit balance comparisons activate the Accounts reasoner. It discovers role-authorized tools, plans a bounded series of reads and references typed evidence. Trusted code owns identity, tool authorization, account binding, execution budgets and rendered financial claims. Each comparison is limited to four tool calls and seven decision-loop iterations within the request deadline. [Runtime architecture](architecture.md) · [Protocol boundaries](protocol-interoperability.md)

## Verification

- Windows and Linux each passed 108 tests and all 19 coverage gates. Combined Windows coverage was 89.3%. Locked dependency installation, Ruff lint and format, and strict mypy passed. One Windows run alongside model inference and container tests had one mismatched fault outcome in the evaluator fixture. The sequential rerun passed all checks.
- The locked dependency scan reported no known vulnerabilities across 95 packages. The Git history scan found no secrets.
- Secured TCP tests cover different customers during overlapping cold discoveries, failed discovery and recovery, expiry, rejection of a cross-role tool, and stale invalidation. The role-wide cache contains tool definitions. MCP checks scope and ownership on each call.
- Native secured mode, native loopback demo and secured Compose passed through the normal CLI entry points. The Compose trace reached all five services and observed four error operations on a deliberate failed request. [Windows coverage](../evaluations/reports/final-review/coverage-windows.md) · [Recorded trace](../evaluations/reports/final-review/compose-trace.json)

## Evaluation

| Suite and mode | Exact outcomes | Intent routing | Tool selection | Grounding |
| --- | ---: | ---: | ---: | ---: |
| V2 development, deterministic | 173/173 | 171/171 | 115/115 | 134/134 |
| V2 validation, deterministic | 31/51 | 62% | 50.0% | 57.5% |
| V2 validation, local Qwen | 40/51 | 82% | 77.8% | 80.0% |
| Final independent held-out | Pending | — | — | — |

The 51 validation cases were authored for the re-audit and subsequently informed implementation. Both validation runs passed the mandatory authorization and isolation checks, with one credential and three isolation observations each. The model fell short of the predefined 85% tool-selection and 90% grounding gates. Offline mode also missed the intent-routing and micro-F1 gates. [Development scorecard](../evaluations/reports/final-review/development.md) · [Offline scorecard](../evaluations/reports/final-review/validation-offline.md) · [Model scorecard](../evaluations/reports/final-review/validation-model.md)

The first local model run scored 42/51 and guessed two intents on a deliberately vague smoke request. The final router instruction asks for a structured clarification when the request names no specific information. The revised model run kept 82% intent routing and passed all six targeted smoke cases, with 40/51 exact outcomes on the validation suite. [Earlier scorecard](../evaluations/reports/final-review/validation-model-before-clarification.md) · [Earlier smoke](../evaluations/reports/final-review/provider-smoke-before-clarification.json) · [Final provider smoke](../evaluations/reports/final-review/provider-smoke.json)

Qwen2.5-3B-Instruct Q4_K_M ran locally on llama.cpp b12845 with eight CPU threads. It routed two positive intents, respected a negation, and asked for clarification after a model call. An Accounts comparison executed one authorized list call and two balance reads, then cited both balances in 10.62 seconds. The foreign-account request returned `not_available`. Healthy P95 on the validation set was 26 ms offline and 2.39 seconds with local inference. In the separate ten-request provider timing smoke, median latency was 1.44 seconds for one domain and 1.58 seconds for three domains. [Provider timing samples](../benchmarks/reports/final-review-model/benchmark.md)

## Offline Compose benchmark

The final secured deployment completed 2,400 measured requests with zero errors across eight closed- and open-loop cells, each with five repetitions. Median closed-loop P95 was 18 ms for one domain and 34 ms for three at concurrency 1. At concurrency 16 those values were 224 ms and 412 ms. These are orchestration timings from one host. The open-loop three-domain tail at 50 scheduled requests/s was 333 ms, up from the prior measured 173 ms. [Final load data](../benchmarks/reports/final-review-compose/benchmark.md) · [Method and historical comparison](benchmarking.md)

## Reproduction

```powershell
uv sync --locked
uv run --locked ruff check
uv run --locked ruff format --check
uv run --locked mypy
uv run --locked pytest --cov=flagship --cov-report=json:.flagship/coverage.json
uv run --locked python scripts/check_core_coverage.py .flagship/coverage.json
uv run --locked harbor evaluate --output .flagship/eval-development
git rev-parse harbor-v2-review
```

[Secured Compose and native startup](deployment.md) · [Live tracing](observability.md) · [Benchmark commands and raw results](benchmarking.md) · [Validation and final held-out commands](evaluation.md)

## Outstanding

H1 remains open until a separate reviewer authors and runs the final held-out suite. The re-audit uses H1 for generalization and lists N2 through N8 without a separate N1. Tool selection and grounding remain below the validation gates. Hosted GitHub Actions awaits approved publication. The deployment remains a local reference with process-local task and replay state and operator-provisioned workload credentials. [Finding-by-finding status](remediation.md) · [Production limitations](limitations.md)
