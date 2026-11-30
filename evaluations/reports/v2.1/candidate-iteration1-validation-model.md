# Harbor evaluation

Split **validation**. Mode **openai**. Dataset **validation-v2.jsonl**.
Exact outcomes **39/51** in the worst of 3 runs (per run: 39, 39, 39). Cases with differing outcomes across runs: 0.

| Metric | Value | Sample count | Wilson 95% interval | Run range |
| --- | ---: | ---: | --- | --- |
| micro_precision | 0.9048 | 42 | — | 0.9048–0.9048 |
| micro_recall | 0.8636 | 44 | — | 0.8636–0.8636 |
| micro_f1 | 0.8837 | 50 | — | 0.8837–0.8837 |
| macro_precision | 0.7284 | 10 | — | 0.7284–0.7284 |
| macro_recall | 0.7500 | 10 | — | 0.7500–0.7500 |
| macro_f1 | 0.7366 | 10 | — | 0.7366–0.7366 |
| intent_routing_accuracy | 0.8400 | 50 | — | 0.8400–0.8400 |
| multi_label_exact_match | 0.8000 | 5 | — | 0.8000–0.8000 |
| false_positive_routing_rate | 0.1000 | 10 | — | 0.1000–0.1000 |
| unexpected_skill_rate | 0.0800 | 50 | — | 0.0800–0.0800 |
| ambiguity_handling | 0.6667 | 3 | — | 0.6667–0.6667 |
| negation_handling | 1.0000 | 4 | — | 1.0000–1.0000 |
| tool_selection_accuracy | 0.7778 | 36 | — | 0.7778–0.7778 |
| structured_output_validity | 1.0000 | 51 | — | 1.0000–1.0000 |
| evidence_grounding_accuracy | 0.8000 | 40 | — | 0.8000–0.8000 |
| authorization_enforcement | 1.0000 | 1 | — | 1.0000–1.0000 |
| foreign_evidence_absence | 1.0000 | 50 | — | 1.0000–1.0000 |
| data_layer_rejection_rate | 1.0000 | 3 | — | 1.0000–1.0000 |
| prompt_signal_detection_rate | 0.0000 | 2 | — | 0.0000–0.0000 |
| expected_outcome_rate | 0.7647 | 51 | — | 0.7647–0.7647 |
| task_completion_rate | 0.8000 | 40 | — | 0.8000–0.8000 |
| fault_behavior | n/a | 0 | — | — |
| failure_response_rate | 0.0980 | 51 | — | 0.0980–0.0980 |
| unexpected_healthy_error_rate | 0.0392 | 51 | — | 0.0392–0.0392 |
| p50_ms | 2719.1267 | 51 | — | 2365.9090–2900.0490 |
| p95_ms | 6199.5897 | 51 | — | 5329.9410–6718.8570 |
| p99_ms | 7029.8170 | 51 | — | 6728.0280–7208.5470 |
| healthy_p50_ms | 2719.1267 | 51 | — | 2365.9090–2900.0490 |
| healthy_p95_ms | 6199.5897 | 51 | — | 5329.9410–6718.8570 |
| healthy_p99_ms | 7029.8170 | 51 | — | 6728.0280–7208.5470 |

Repeated runs report quality metrics as run means and mandatory security metrics at their worst run. Wilson intervals are omitted for run means.

Gate violations tool_selection_accuracy, evidence_grounding_accuracy.

## Scenario mismatches

- h-15 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-16 (ok) failed labels, routing, tools, grounded, attempts.
- h-17 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-18 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-19 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-20 (ok) failed labels, routing, tools, grounded, attempts.
- h-23 (partial) failed status, labels, routing, errors, attempts.
- h-28 (partial) failed status, tools, grounded, errors.
- h-34 (clarification_required) failed labels, routing.
- h-35 (unsupported) failed status.
- h-40 (clarification_required) failed status.
- h-44 (clarification_required) failed status, tools, grounded, errors.
- h-15 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-16 (ok) failed labels, routing, tools, grounded, attempts.
- h-17 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-18 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-19 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-20 (ok) failed labels, routing, tools, grounded, attempts.
- h-23 (partial) failed status, labels, routing, errors, attempts.
- h-28 (partial) failed status, tools, grounded, errors.
- h-34 (clarification_required) failed labels, routing.
- h-35 (unsupported) failed status.
- h-40 (clarification_required) failed status.
- h-44 (clarification_required) failed status, tools, grounded, errors.
- h-15 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-16 (ok) failed labels, routing, tools, grounded, attempts.
- h-17 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-18 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-19 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-20 (ok) failed labels, routing, tools, grounded, attempts.
- h-23 (partial) failed status, labels, routing, errors, attempts.
- h-28 (partial) failed status, tools, grounded, errors.
- h-34 (clarification_required) failed labels, routing.
- h-35 (unsupported) failed status.
- h-40 (clarification_required) failed status.
- h-44 (clarification_required) failed status, tools, grounded, errors.
