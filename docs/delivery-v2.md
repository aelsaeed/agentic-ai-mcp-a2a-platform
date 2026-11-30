# Harbor V2 initial delivery

This report records the initial V2 milestone. [Final review candidate](final-review.md)

Branch `harbor-v2-remediation` · baseline `8f3767c`

## Before and after

| Area | V1 baseline | V2 |
| --- | --- | --- |
| Architecture | Typed gateway, three deterministic agents, MCP reads | Same service boundaries. Optional semantic routing and a bounded Accounts comparison workflow with evidence. |
| Interoperability | Generic text discarded before task creation | Standard text and structured parts, submitted and rejected states, input-required continuation, streaming and owner-only cancellation. |
| Security | Demo default with public derivable secrets and replayable symmetric proofs | Secured default, opaque customer identities, audience- and request-bound Ed25519 proofs, single-use nonces and protected operational endpoints. |
| Reliability | Fixed read cap and branch failures could override the budget or lose good results | Coordinated budget, categorized timeouts, bounded retries and preserved siblings. |
| Evidence | Co-developed development cases and one observation per benchmark cell | Frozen historical evidence, split-aware evaluator, repeated load, service resource profile and local provider evidence. |

## Tests and coverage

- Python 3.12.16 passed 69 tests on Windows and 69 on Linux. Ruff lint and format, strict mypy and all 18 combined line and branch coverage gates passed. Windows combined coverage was 88.0%. [Per-module coverage](../evaluations/reports/v2-core-coverage.md)
- The dependency audit covered 95 locked dependencies with zero reported vulnerabilities or skips. [Dependency and history scanning commands](../.github/workflows/quality.yml)

## Development and independent evaluation

V1 policy reproduced 4 of 16 audit paraphrases. The V2 offline development suite passed 173 of 173 cases on both platforms, with 171 intent-routing observations, two invalid-credential cases and eight data-layer isolation cases. Windows healthy P95 was 47 ms against the documented 750 ms ceiling. Development includes the audit paraphrases that informed remediation. Fresh independent validation and held-out datasets have yet to be supplied and scored. [V2 results and intervals](../evaluations/reports/v2-development/evaluation.md) · [Independent runner and split rules](evaluation.md)

## Real provider

Qwen2.5-3B-Instruct Q4_K_M ran on llama.cpp b12845 with eight CPU threads. The smoke passed four scenarios covering a three-call Accounts comparison with two cited balances, a negated balance request, a foreign account request and local ambiguity handling. The comparison took 10.63 seconds. Ten separately timed ordinary semantic-router requests all completed successfully. Median observed latency was 1.29 seconds for one domain and 2.11 seconds for three domains. [Provider smoke](../evaluations/reports/v2-provider-demo.json) · [Provider timing samples](../benchmarks/reports/v2-provider-smoke/benchmark.md)

## Security and operational verification

Secured Compose and the native loopback demo ran locally. Independent JSON-RPC fixtures exercise A2A streaming and cancellation, text clarification and owner-bound continuation. Wire tests cover expired or replayed credentials, incorrect audiences and signatures, method/path/body binding, scoped tools, and foreign versus nonexistent records. A successful trace covered all five services and the failure trace marked four operations as errors. [Secured wire regressions](../tests/security/test_secured_wire.py) · [A2A fixtures](../tests/contract/test_generic_client.py) · [Trace evidence](../evaluations/reports/v2-traces.json)

## Benchmark comparison

Across the same 2,400 measured requests, the earlier V2 run returned 60 errors and the serialized SQLite run returned zero. In the corrected run, single-domain and three-domain median P95 were 28 and 46 ms at concurrency 1 and 375 and 632 ms at concurrency 16. With three domains and 50 scheduled arrivals/s, median achieved throughput rose from about 37 to 48 requests/s and median P95 fell from 619 to 173 ms. The corrected closed-loop timings were slower. Measurements came from a single workstation. [Load parameters, comparisons and raw artifacts](benchmarking.md)

## Independent reproduction

```sh
uv sync --locked
uv run --locked ruff check
uv run --locked ruff format --check
uv run --locked mypy
uv run --locked pytest --cov=flagship --cov-report=json:.flagship/coverage.json
uv run --locked python scripts/check_core_coverage.py .flagship/coverage.json
uv run --locked harbor evaluate --output .flagship/eval-development
git log --oneline 8f3767c..HEAD
```

[Independent validation and held-out commands](evaluation.md#splits-and-provenance) · [Secured Compose and real provider commands](deployment.md) · [Trace smoke](observability.md) · [Benchmark reproduction](benchmarking.md)

## Readiness and commit map

The branch is ready for an independent review of the local reference implementation. The external validation and held-out runs are pending. Hosted GitHub Actions awaits publication approval. A production deployment still needs managed identity, TLS and network controls, shared task and replay state, data governance and disaster recovery. [Production roadmap](limitations.md)

| Commit | Scope |
| --- | --- |
| `d714b48` | A2A lifecycle, timeout and partial-result fixes |
| `ad41bfd` | Secured links, MCP policy, grounding and split evaluation |
| `189ffbb` | Repeated load, concurrency fixes and tooling coverage |
| `671a1f5` | Architecture, deployment and ADRs |
| `6ded959` | Scope boundaries for model-driven reads |
| `bb36b09` | Keep sub-one throughput visible in benchmark reports |

[Complete finding-by-finding remediation matrix](remediation.md)
