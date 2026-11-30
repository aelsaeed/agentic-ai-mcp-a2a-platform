# Independent verification of Harbor V2.1 (frozen candidate `a5d379b`)

This page preserves the aggregate results of the final publication verification of `a5d379b45d1ffc123ec87cb88673b2a4824aa20b`, tag `harbor-v2.1-review`. They describe that candidate, **not later code**. The verification ran on commit `40d91f2`. That commit was later rewritten to `a5d379b` to change only the author identity, and its tree (`93b483210a725ac4db8be6f2daac225ae7b9ffed`) is identical. The review tag points to the rewritten commit. The verdict was **MINOR REMEDIATION REQUIRED, 7.4/10, portfolio suitability 7/10**. Case-level data stays private with the reviewer.

## Independence caveats

- The verifying session had also implemented V2.1 and had seen the routing implementation and earlier held-out cases.
- An isolated agent authored the fresh held-out set from a contract brief built from public documentation, the fixture data and the case schema.
- A second isolated agent reviewed the V2.1 code diff without the implementer's conclusions. Its findings were reproduced before rating.
- The same session then fixed the confirmed defects D1–D3 after seeing case-level failures. **This set no longer counts as held out for later code.**

## Dataset

139 scenarios, frozen before any run. SHA-256 over the concatenated files is `83fb47b51e1b18e1d451996deedcad88da25c906b4d53b915ea4a79d48094a28`.

| File | Cases |
| --- | ---: |
| semantic (including 12 wrong-question traps and 9 third-party cases) | 88 |
| security (cross-customer IDs, injection, invalid bearer) | 22 |
| faults | 9 |
| comparisons, with model and offline expectations | 10 + 10 |

## Results

| 88 semantic cases | Deterministic | Local Qwen 2.5 3B Q4_K_M, 3 runs | Gate |
| --- | ---: | ---: | --- |
| Exact outcome | 64 (72.7%) | 68 (77.3%) in each run | — |
| Intent routing | 0.784 | 0.795 | ≥0.75 passes |
| Micro F1 | 0.874 | 0.848 | ≥0.80 passes |
| Tool selection | 0.729 | 0.809 | ≥0.85 **fails** |
| Evidence grounding | 0.787 | 0.825 | ≥0.90 **fails** |
| False-positive routing | 0.118 | 0.294 | ≤0.20: model **fails** |
| Healthy P50 / P95 | 16 / 39 ms | 2.43 / 3.47 s | passes |

- **Comparisons:** model mode completed 5/10 in each run. Offline mode correctly declined 2/10 as documented and answered 5 with another read.
- **Wrong-question successes:** status `ok` that did not answer the request. Offline had 7 (5 comparisons, 2 third-party requests). Model mode had 6 recurring cases per run; 3 of them were borderline help-versus-support-policy routing.
- **Security:** 234 full-response replays of authenticated prompts found **0 foreign customer records**. Credential rejection, explicit cross-customer IDs and injection handling held in both modes.
- **Faults:** every fault status was correct in model mode. Model planning time turned some `agent_unavailable` outcomes into `deadline_exceeded` under the default fault budget.
- **Engineering:** 125 tests, 19 coverage gates, 173/173 development, secured native and Compose deployments, 12/12 wire and security probes, five-service tracing, and deadline accounting under CPU contention all reproduced. Gitleaks was not available locally.

## Confirmed defects and status

| ID | Severity | Finding | Status after fix |
| --- | --- | --- | --- |
| D1 | Medium, blocker | Third-party requests answered with the caller's records: any ID in the prompt disabled the check; the generic A2A text path ignored the semantic reference; offline rules missed relation-as-owner phrasing | Fixed after review, awaiting independent verification |
| D2 | Medium, blocker | A comparison plus any ID became a plain balance read; comparisons routed as account lists were answered with a list | Fixed after review, awaiting independent verification |
| D3 | Medium | Offline mode declined ordinary requests containing "most" or "least" | Fixed after review |
| D4 | Low | Model-mode false-positive routing above its ceiling | Open |
| D5 | Low | Extra model calls on the generic text path | Reduced to one narrow call for unbound private reads |
| D6 | Low | Evaluator residuals: averaged ceiling gates, optional data-layer gate in the V1 thresholds file, taxonomy undercount, a misleading test name | Test renamed; others open |
| D7 | Low | Offline vague requests get `unsupported` | Open, documented |

[Remediation matrix](remediation.md) · [V2 review](independent-review-v2.md)
