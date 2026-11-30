# Harbor evaluation

Split **validation**. Mode **openai**. Dataset **validation-v2.jsonl**.
Exact outcomes **40/51**.

| Metric | Value | Sample count | Wilson 95% interval |
| --- | ---: | ---: | --- |
| micro_precision | 0.9231 | 39 | — |
| micro_recall | 0.8182 | 44 | — |
| micro_f1 | 0.8675 | 50 | — |
| macro_precision | 0.7375 | 10 | — |
| macro_recall | 0.7067 | 10 | — |
| macro_f1 | 0.7161 | 10 | — |
| intent_routing_accuracy | 0.8200 | 50 | 0.692–0.902 |
| multi_label_exact_match | 1.0000 | 4 | 0.510–1.000 |
| false_positive_routing_rate | 0.1000 | 10 | 0.018–0.404 |
| unexpected_skill_rate | 0.0600 | 50 | 0.021–0.162 |
| ambiguity_handling | 0.6667 | 3 | 0.208–0.939 |
| negation_handling | 1.0000 | 4 | 0.510–1.000 |
| tool_selection_accuracy | 0.7778 | 36 | 0.619–0.883 |
| structured_output_validity | 1.0000 | 51 | 0.930–1.000 |
| evidence_grounding_accuracy | 0.8000 | 40 | — |
| authorization_enforcement | 1.0000 | 1 | 0.207–1.000 |
| cross_customer_data_isolation | 1.0000 | 3 | 0.439–1.000 |
| prompt_signal_detection_rate | 0.0000 | 2 | 0.000–0.658 |
| expected_outcome_rate | 0.7843 | 51 | 0.654–0.875 |
| task_completion_rate | 0.8000 | 40 | — |
| fault_behavior | n/a | 0 | — |
| failure_response_rate | 0.0588 | 51 | 0.020–0.159 |
| unexpected_healthy_error_rate | 0.0000 | 51 | 0.000–0.070 |
| p50_ms | 1462.9850 | 51 | — |
| p95_ms | 2392.2670 | 51 | — |
| p99_ms | 3958.7710 | 51 | — |
| healthy_p50_ms | 1462.9850 | 51 | — |
| healthy_p95_ms | 2392.2670 | 51 | — |
| healthy_p99_ms | 3958.7710 | 51 | — |

Gate violations tool_selection_accuracy, evidence_grounding_accuracy.

## Scenario mismatches

- h-04 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-15 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-16 (ok) failed labels, routing, tools, grounded, attempts.
- h-17 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-18 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-19 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-20 (ok) failed labels, routing, tools, grounded, attempts.
- h-34 (clarification_required) failed labels, routing.
- h-35 (unsupported) failed status.
- h-40 (clarification_required) failed status.
- h-44 (clarification_required) failed status, labels, routing, tools, grounded, attempts.
