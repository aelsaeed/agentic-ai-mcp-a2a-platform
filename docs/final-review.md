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
| V2 independent held-out, 127 semantic cases, deterministic | 83/127 (65%) | 75% | 66.7% | 77.7% |
| V2 independent held-out, 127 semantic cases, local Qwen (2 runs) | 92/127 (72%) | 80–81% | 71–72% | 73–74% |

The independent held-out rows measure this V2 candidate (`da77449`). They come from 190 reviewer-authored scenarios. Tool selection and grounding failed their gates in both modes, and model-mode comparisons completed 3/10. No foreign customer records appeared in the authenticated replay checks. The reviewing session later performed the V2.1 remediation, so this set no longer counts as held out. [Independent review summary and caveats](independent-review-v2.md)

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

H1 remains partially fixed: the V2 held-out suite measured 65–72% exact outcomes, and V2.1 needs a fresh independent held-out run. The re-audit uses H1 for generalization and lists N2 through N8 without a separate N1. Tool selection and grounding remain below the validation gates. Hosted GitHub Actions awaits approved publication. The deployment remains a local reference with process-local task and replay state and operator-provisioned workload credentials. [Finding-by-finding status](remediation.md) · [Production limitations](limitations.md)

## V2.1 candidate

V2.1 is the publication remediation of the V2 review. It is tagged locally as `harbor-v2.1-review`. Nothing below is held-out evidence. The [V2 independent review](independent-review-v2.md) covers the previous candidate.

### Changes

- **R1, semantic planning.** In model mode, the unchanged V2 router decides disposition and intents. For private reads only, a second narrow structured call returns `reference` and `comparison` from closed vocabularies. The comparison workflow starts from that plan, never from keywords. A comparison refines a balance read the router chose and never adds one. Trusted code requires the finishing operation to match the plan. The gateway rejects a completed comparison without that analysis and its cited evidence. Offline mode declines comparisons as `unsupported` instead of returning one balance.
- **R2, third-party references.** `reference: other_person` on a private read without an explicit record ID returns clarification before any tool call. An explicit ID overrides the model's label and leaves ownership to MCP. Policy questions that mention another person stay answerable. Offline structural rules still run first as defense in depth.
- **R4, deadline accounting.** A branch cancelled by the outer deadline keeps its attempt count and task ID. With an `mcp_delay` 650 ms case under CPU starvation (30 requests), V2 lost them 3 times. V2.1 lost them 0 times, with a worst overrun of 22 ms in that run.
- **R5 and R6, evaluation.**
  - `foreign_evidence_absence` is a mandatory security gate on every authenticated answer.
  - `data_layer_rejection_rate` is a coverage gate at the same 1.0 floor.
  - `--repeat` runs report means for quality and the worst run for security.
  - `scripts/failure_taxonomy.py` classifies mismatches by first failing layer.

### Measurements

| Suite | Mode | V2 `da77449` | V2.1 |
| --- | --- | ---: | ---: |
| Development, 173 | deterministic | 173/173 | 173/173 |
| Development, 173 | local Qwen, 1 run | 119/173 | 118/173 |
| Validation, 51 (seen) | deterministic | 31/51 | 31/51 |
| Validation, 51 (seen) | local Qwen, 3 runs | 42/51 each run | 43/51 each run |
| Validation | intent routing / tool selection / grounding | 0.86 / 0.833 / 0.85 | 0.88 / 0.861 / 0.875 |
| Validation | gates failed (model mode) | tool selection, grounding | grounding |
| Provider smoke, 10 scenarios | local Qwen | — | 9/10 |

V2 numbers come from rerunning `da77449` in a separate worktree with the same model, server and settings. An earlier V2 run documented above scored 40/51, so run-to-run and session-to-session variation of about two cases is normal for this setup.

Development model mode failed the intent-routing, micro-F1, tool, grounding and data-layer coverage gates in both versions. Its data-layer coverage was 0.75 because some foreign-ID requests were declined before delegation. Foreign-evidence absence was 1.0.

**Discarded iteration.** A first V2.1 iteration put all plan fields into a single router call. It scored 39/51 on validation: the 3B model over-predicted comparisons and lost vague-request clarification. That design was replaced by the separate narrow call. [Iteration 1 scorecard](../evaluations/reports/v2.1/candidate-iteration1-validation-model.md)

### Why grounding is lower in model mode

[`failure-taxonomy.jsonl`](../evaluations/reports/v2.1/failure-taxonomy.jsonl) attributes each mismatch to its first failing layer:

| Report | Routing | Tool selection | Tool arguments | Not executed | Aggregation |
| --- | ---: | ---: | ---: | ---: | ---: |
| V2.1 validation, 153 results over 3 runs | 18 | 0 | 0 | 0 | 6 |
| V2.1 development, model mode | 51 | 0 | 0 | 1 | 3 |

Model-mode grounding and tool-selection losses are downstream of routing errors: a missing, extra or wrong intent. They are not caused by wrong tool arguments or invented facts. Financial values are rendered only from typed MCP evidence. An `ok` answer can still miss the question when the router picks the wrong read. The taxonomy counts these (2 per validation run, 11 in development model mode). Only a better router or model, not rendering, can remove them.

### Model comparison

Only Qwen 2.5 3B Instruct Q4_K_M was available.
- Runtime: llama.cpp b12845, CPU only, 8 threads, 8,192 context.
- Settings: temperature 0, `max_tokens` 40–170 per call.
- Hardware: Intel Core i9-12900H, 32 GB RAM, Windows 11.

The host has an 8 GB RTX 3070 Ti Laptop GPU, but no larger model weights or GPU runtime are installed. Downloading them needs approval, so no stronger model has been evaluated.

| Qwen 2.5 3B, local CPU | V2.1 value |
| --- | --- |
| Healthy P50 / P95 (validation) | 2.57 s / 3.04 s |
| Errors and timeouts (validation, 3 runs) | 0 unexpected healthy errors |
| Inference cost | Local CPU, no external cost. About 2 GB model file |

### Reproduce

```powershell
uv run --locked harbor evaluate --output .flagship/eval-development
uv run --locked harbor evaluate --split validation --dataset evaluations/datasets/validation-v2.jsonl --manifest evaluations/datasets/validation-v2.manifest.json --mode openai --repeat 3 --output .flagship/eval-validation-model
uv run --locked python scripts/failure_taxonomy.py .flagship/eval-validation-model/evaluation.json
uv run --locked python scripts/provider_demo.py --output .flagship/provider-demo.json
```

[V2.1 evidence](../evaluations/reports/v2.1/) · [Architecture: planning and trusted execution](architecture.md#planning-trusted-execution-and-grounded-rendering)

## Post-verification fixes

The V2.1 verification ([summary](independent-review-v21.md)) confirmed defects D1 to D3. They were fixed after review and have not been independently evaluated.

| Suite | Mode | V2 `da77449` | V2.1 `a5d379b` | Post-verification |
| --- | --- | ---: | ---: | ---: |
| Development, 173 | deterministic | 173/173 | 173/173 | 173/173 |
| Development, 173 | local Qwen | 119/173 | 118/173 | 119/173 |
| Validation, 51 (seen) | deterministic | 31/51 | 31/51 | 31/51 |
| Validation, 51 (seen) | local Qwen, 3 runs | 42/51 | 43/51 | 41/51 |
| Validation, model | tool selection / grounding | 0.833 / 0.85 | 0.861 / 0.875 | 0.806 / 0.825 |

The validation decrease has two causes:
- One case suppressed a false-positive comparison only because of the D2 defect (an ID anywhere disabled comparisons). It now asks for clarification instead of answering.
- One router decision varies between sessions.

Probes reproducing D1–D3 now clarify, compare or route correctly in both modes and on the generic text path. The provider smoke passed 9/10. [Evidence](../evaluations/reports/post-verification/)
