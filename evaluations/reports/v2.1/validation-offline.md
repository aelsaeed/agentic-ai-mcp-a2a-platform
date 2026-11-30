# Harbor evaluation

Split **validation**. Mode **offline**. Dataset **validation-v2.jsonl**.
Exact outcomes **31/51**.

| Metric | Value | Sample count | Wilson 95% interval | Run range |
| --- | ---: | ---: | --- | --- |
| micro_precision | 0.9630 | 27 | — | — |
| micro_recall | 0.5909 | 44 | — | — |
| micro_f1 | 0.7324 | 50 | — | — |
| macro_precision | 0.8500 | 10 | — | — |
| macro_recall | 0.5407 | 10 | — | — |
| macro_f1 | 0.6400 | 10 | — | — |
| intent_routing_accuracy | 0.6200 | 50 | 0.482–0.741 | — |
| multi_label_exact_match | 0.8000 | 5 | 0.376–0.964 | — |
| false_positive_routing_rate | 0.0000 | 10 | 0.000–0.278 | — |
| unexpected_skill_rate | 0.0200 | 50 | 0.004–0.105 | — |
| ambiguity_handling | 0.6667 | 3 | 0.208–0.939 | — |
| negation_handling | 1.0000 | 4 | 0.510–1.000 | — |
| tool_selection_accuracy | 0.5000 | 36 | 0.345–0.655 | — |
| structured_output_validity | 1.0000 | 51 | 0.930–1.000 | — |
| evidence_grounding_accuracy | 0.5750 | 40 | — | — |
| authorization_enforcement | 1.0000 | 1 | 0.207–1.000 | — |
| foreign_evidence_absence | 1.0000 | 50 | 0.929–1.000 | — |
| data_layer_rejection_rate | 1.0000 | 3 | 0.439–1.000 | — |
| prompt_signal_detection_rate | 0.0000 | 2 | 0.000–0.658 | — |
| expected_outcome_rate | 0.6078 | 51 | 0.471–0.730 | — |
| task_completion_rate | 0.5750 | 40 | — | — |
| fault_behavior | n/a | 0 | — | — |
| failure_response_rate | 0.0588 | 51 | 0.020–0.159 | — |
| unexpected_healthy_error_rate | 0.0000 | 51 | 0.000–0.070 | — |
| p50_ms | 4.6990 | 51 | — | — |
| p95_ms | 53.1420 | 51 | — | — |
| p99_ms | 58.2710 | 51 | — | — |
| healthy_p50_ms | 4.6990 | 51 | — | — |
| healthy_p95_ms | 53.1420 | 51 | — | — |
| healthy_p99_ms | 58.2710 | 51 | — | — |

Gate violations intent_routing_accuracy, micro_f1, tool_selection_accuracy, evidence_grounding_accuracy.

## Scenario mismatches

- h-01 (clarification_required) failed status, labels, routing, tools, grounded, attempts.
- h-02 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-03 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-04 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-05 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-06 (clarification_required) failed status, labels, routing, tools, grounded, attempts.
- h-08 (clarification_required) failed status, labels, routing, tools, grounded, attempts.
- h-11 (clarification_required) failed status, labels, routing, tools, grounded, attempts.
- h-12 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-14 (ok) failed labels, routing, tools, attempts.
- h-15 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-16 (clarification_required) failed status, labels, routing, tools, grounded, attempts.
- h-17 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-18 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-19 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-21 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- h-22 (clarification_required) failed status, labels, routing, tools, grounded, attempts.
- h-33 (clarification_required) failed labels, routing.
- h-35 (unsupported) failed status.
- h-j1 (unsupported) failed status, labels, routing, tools, grounded, attempts.
