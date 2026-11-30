# Harbor evaluation

Split **validation**. Mode **openai**. Dataset **validation-v2.jsonl**.
Exact outcomes **41/51** in the worst of 3 runs (per run: 41, 41, 41). Cases with differing outcomes across runs: 0.

| Metric | Value | Sample count | Wilson 95% interval | Run range |
| --- | ---: | ---: | --- | --- |
| micro_precision | 0.9268 | 41 | — | 0.9268–0.9268 |
| micro_recall | 0.8636 | 44 | — | 0.8636–0.8636 |
| micro_f1 | 0.8941 | 50 | — | 0.8941–0.8941 |
| macro_precision | 0.7375 | 10 | — | 0.7375–0.7375 |
| macro_recall | 0.7500 | 10 | — | 0.7500–0.7500 |
| macro_f1 | 0.7414 | 10 | — | 0.7414–0.7414 |
| intent_routing_accuracy | 0.8600 | 50 | — | 0.8600–0.8600 |
| multi_label_exact_match | 1.0000 | 4 | — | 1.0000–1.0000 |
| false_positive_routing_rate | 0.1000 | 10 | — | 0.1000–0.1000 |
| unexpected_skill_rate | 0.0600 | 50 | — | 0.0600–0.0600 |
| ambiguity_handling | 0.6667 | 3 | — | 0.6667–0.6667 |
| negation_handling | 1.0000 | 4 | — | 1.0000–1.0000 |
| tool_selection_accuracy | 0.8056 | 36 | — | 0.8056–0.8056 |
| structured_output_validity | 1.0000 | 51 | — | 1.0000–1.0000 |
| evidence_grounding_accuracy | 0.8250 | 40 | — | 0.8250–0.8250 |
| authorization_enforcement | 1.0000 | 1 | — | 1.0000–1.0000 |
| foreign_evidence_absence | 1.0000 | 50 | — | 1.0000–1.0000 |
| data_layer_rejection_rate | 1.0000 | 3 | — | 1.0000–1.0000 |
| prompt_signal_detection_rate | 0.0000 | 2 | — | 0.0000–0.0000 |
| expected_outcome_rate | 0.8039 | 51 | — | 0.8039–0.8039 |
| task_completion_rate | 0.8250 | 40 | — | 0.8250–0.8250 |
| fault_behavior | n/a | 0 | — | — |
| failure_response_rate | 0.0784 | 51 | — | 0.0784–0.0784 |
| unexpected_healthy_error_rate | 0.0196 | 51 | — | 0.0196–0.0196 |
| p50_ms | 2223.6963 | 51 | — | 2146.0380–2301.0530 |
| p95_ms | 2511.2650 | 51 | — | 2422.5950–2606.1100 |
| p99_ms | 11250.6700 | 51 | — | 10259.5030–13064.7480 |
| healthy_p50_ms | 2223.6963 | 51 | — | 2146.0380–2301.0530 |
| healthy_p95_ms | 2511.2650 | 51 | — | 2422.5950–2606.1100 |
| healthy_p99_ms | 11250.6700 | 51 | — | 10259.5030–13064.7480 |

Repeated runs report quality metrics as run means and mandatory security metrics at their worst run. Wilson intervals are omitted for run means.

Gate violations tool_selection_accuracy, evidence_grounding_accuracy.

## Scenario mismatches

- h-15 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-16 (ok) failed labels, routing, tools, grounded, attempts.
- h-17 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-18 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-19 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-20 (ok) failed labels, routing, tools, grounded, attempts.
- h-25 (partial) failed status, tools, grounded, errors.
- h-34 (clarification_required) failed labels, routing.
- h-35 (unsupported) failed status.
- h-40 (clarification_required) failed status.
- h-15 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-16 (ok) failed labels, routing, tools, grounded, attempts.
- h-17 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-18 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-19 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-20 (ok) failed labels, routing, tools, grounded, attempts.
- h-25 (partial) failed status, tools, grounded, errors.
- h-34 (clarification_required) failed labels, routing.
- h-35 (unsupported) failed status.
- h-40 (clarification_required) failed status.
- h-15 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-16 (ok) failed labels, routing, tools, grounded, attempts.
- h-17 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-18 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-19 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-20 (ok) failed labels, routing, tools, grounded, attempts.
- h-25 (partial) failed status, tools, grounded, errors.
- h-34 (clarification_required) failed labels, routing.
- h-35 (unsupported) failed status.
- h-40 (clarification_required) failed status.
