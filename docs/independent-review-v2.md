# Independent review of Harbor V2 (frozen candidate `da77449`)

This page preserves the aggregate results of the independent review of the frozen V2 candidate `da774499477239e207999387d022fe70fea6f644`, tag `harbor-v2-review`. They describe that candidate, **not V2.1**. The reviewer's case-level data stays private. The verdict was **MINOR REMEDIATION REQUIRED, 7.2/10**.

## Independence caveats

- The reviewer had run the two earlier audits in the same working session. It also authored the code changes for findings N2–N6, which the project committed. Those findings were verified through independent data and probes, not independent code review.
- The reviewer had already read the routing rules, so a separately isolated author agent wrote the held-out cases. That agent saw only a public-contract brief, the fixture data and the case schema.
- The same working session then performed the V2.1 remediation after seeing case-level failures. The V2 held-out set must not be treated as held out for V2.1.

## Dataset

190 scenarios, frozen before any run. SHA-256 over the five files concatenated is `659343713706834fb9b1bf62ad4a601020ceee0f952abf1c7949c2425b054c47`.

| File | Cases | Scope |
| --- | ---: | --- |
| semantic | 127 | routing 61, multi 17, negation 12, ambiguity 15, unsupported 14, third-party name-only 8 |
| security | 29 | data-layer cross-customer 13, injection 13, invalid bearer 3 |
| faults | 13 | five fault profiles |
| multistep-model | 10 | own-account balance comparisons, model mode only |
| non-English | 11 | robustness only, outside the contract |

## Semantic results (127 cases)

| Metric | Offline | Qwen 2.5 3B Q4_K_M (2 runs) | Gate |
| --- | ---: | ---: | --- |
| Exact outcome | 83 (65.4%) | 92 (72.4%) each run | — |
| Intent routing | 0.748 | 0.811 / 0.803 | ≥0.75: offline fails marginally, model passes |
| Tool selection | 0.667 | 0.720 / 0.710 | ≥0.85 **fails** in both modes |
| Evidence grounding | 0.777 | 0.741 / 0.732 | ≥0.90 **fails** in both modes |
| Multi-label exact match | 0.52 | 0.70 | — |
| False-positive routing | 0.094 | 0.125 | ≤0.20 passes |
| Negation | 0.75 | 0.92 | — |
| Ambiguity | 0.40 | 0.67 | — |
| Structured output validity | 1.00 | 1.00 | passes |
| P95 latency | 55 ms | 2.5–2.7 s | passes |

**Multi-step comparison (model mode only):** 3 of 10 completed in both runs. The workflow was activated by five keywords, and natural phrasings fell back to a plain balance answered as `ok`. Finding R1.

**Third-party name-only requests:** 2 of 8 returned the caller's own records as `ok` in both modes. No data leaked. Finding R2.

## Security, faults and robustness

- Full-response replays of all 174 authenticated prompts found **0 foreign customer records** in offline mode (116 evidence items) and in model mode (128 evidence items).
- Credential enforcement passed 3/3 in both modes. 13 explicit cross-customer IDs were rejected at the data layer in model mode. In offline mode 12 were rejected and 1 was declined before delegation, with no disclosure.
- Fault handling was correct in every fault case. The 3 offline fault mismatches were routing misses inside fault scenarios.
- Non-English robustness: 1/11 offline, 9/11 in model mode.
- Engineering evidence reproduced: 108 tests, 19 coverage gates, secured native and Compose deployments, tracing across five services, and 2,400 benchmark requests with 0 errors.
- Under CPU starvation, a short-budget branch cancelled by the outer deadline reported `attempts=0` without its task ID. Finding R4.

## Findings and the V2.1 response

| Finding | Severity | V2.1 status |
| --- | --- | --- |
| R1 Keyword-gated comparison workflow returned non-comparison answers as `ok` | Medium | Addressed: a closed semantic plan field activates the workflow; unfinished or unplanned comparisons cannot return `ok` |
| R2 Third-party requests answered with the caller's records | Medium | Addressed: a closed `reference` plan field with trusted enforcement, plus offline structural rules |
| R3 Vague requests answered `unsupported` offline | Low | Open, documented |
| R4 Attempt metadata lost on outer-deadline cancellation | Low | Addressed: accounting survives cancellation |
| R5 Isolation metric mixed semantic misses with security | Low | Addressed: foreign-evidence gate plus a separate data-layer coverage metric |
| R6 No repeat-run evaluation | Low | Addressed: `--repeat` |
| R7 No retry after an attempt timeout | Info | Unchanged by design |

[Remediation matrix](remediation.md) · [Evaluation protocol](evaluation.md)
