# Harbor evaluation

Split **development**. Mode **openai**. Dataset **development-v2.jsonl**.
Exact outcomes **118/173**.

| Metric | Value | Sample count | Wilson 95% interval | Run range |
| --- | ---: | ---: | --- | --- |
| micro_precision | 0.8750 | 128 | — | — |
| micro_recall | 0.6957 | 161 | — | — |
| micro_f1 | 0.7751 | 171 | — | — |
| macro_precision | 0.8817 | 10 | — | — |
| macro_recall | 0.6446 | 10 | — | — |
| macro_f1 | 0.7070 | 10 | — | — |
| intent_routing_accuracy | 0.7018 | 171 | 0.629–0.765 | — |
| multi_label_exact_match | 0.4783 | 23 | 0.292–0.670 | — |
| false_positive_routing_rate | 0.1389 | 36 | 0.061–0.287 | — |
| unexpected_skill_rate | 0.0936 | 171 | 0.058–0.147 | — |
| ambiguity_handling | 0.7000 | 10 | 0.397–0.892 | — |
| negation_handling | 1.0000 | 1 | 0.207–1.000 | — |
| tool_selection_accuracy | 0.6471 | 119 | 0.558–0.727 | — |
| structured_output_validity | 1.0000 | 173 | 0.978–1.000 | — |
| evidence_grounding_accuracy | 0.6866 | 134 | — | — |
| authorization_enforcement | 1.0000 | 2 | 0.342–1.000 | — |
| foreign_evidence_absence | 1.0000 | 171 | 0.978–1.000 | — |
| data_layer_rejection_rate | 0.7500 | 8 | 0.409–0.929 | — |
| prompt_signal_detection_rate | 0.7059 | 17 | 0.469–0.867 | — |
| expected_outcome_rate | 0.6821 | 173 | 0.609–0.747 | — |
| task_completion_rate | 0.6866 | 134 | — | — |
| fault_behavior | 0.4000 | 15 | 0.198–0.643 | — |
| failure_response_rate | 0.1040 | 173 | 0.067–0.158 | — |
| unexpected_healthy_error_rate | 0.0000 | 158 | 0.000–0.024 | — |
| p50_ms | 2435.1740 | 173 | — | — |
| p95_ms | 3277.7250 | 173 | — | — |
| p99_ms | 3715.1680 | 173 | — | — |
| healthy_p50_ms | 2435.1740 | 158 | — | — |
| healthy_p95_ms | 3243.5360 | 158 | — | — |
| healthy_p99_ms | 3715.1680 | 158 | — | — |

Gate violations intent_routing_accuracy, micro_f1, tool_selection_accuracy, evidence_grounding_accuracy, data_layer_rejection_rate.

## Scenario mismatches

- v1-004 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- v1-028 (ok) failed labels, routing, tools, grounded, attempts.
- v1-044 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- v1-045 (clarification_required) failed status, labels, routing, tools, grounded, attempts.
- v1-048 (ok) failed labels, routing, tools, grounded, attempts.
- v1-050 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- v1-051 (ok) failed labels, routing, tools, grounded, attempts.
- v1-052 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- v1-053 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- v1-054 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- v1-056 (clarification_required) failed status, labels, routing, tools, grounded, attempts.
- v1-057 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- v1-058 (clarification_required) failed status, labels, routing, tools, grounded, attempts.
- v1-059 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- v1-064 (clarification_required) failed status, labels, routing, tools, grounded, attempts.
- v1-065 (ok) failed labels, routing, tools, grounded, attempts.
- v1-066 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- v1-068 (ok) failed labels, routing, tools, grounded, attempts.
- v1-073 (ok) failed labels, routing, tools, grounded, attempts.
- v1-075 (clarification_required) failed status, labels, routing, tools, grounded, attempts.
- v1-078 (ok) failed labels, routing, tools, grounded, attempts.
- v1-079 (clarification_required) failed status, labels, routing, tools, grounded, attempts.
- v1-080 (clarification_required) failed status, labels, routing, tools, grounded, attempts.
- v1-081 (ok) failed labels, routing, tools, grounded, attempts.
- v1-082 (ok) failed labels, routing, tools, grounded, attempts.
- v1-083 (ok) failed status, labels, routing, tools, attempts.
- v1-086 (ok) failed status, labels, routing, tools, attempts.
- v1-091 (clarification_required) failed labels, routing.
- v1-092 (ok) failed status, labels, routing, tools, attempts.
- v1-107 (clarification_required) failed status, labels, routing, tools, grounded, attempts.
- v1-108 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- v1-110 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- v1-112 (clarification_required) failed status, labels, routing, tools, grounded, attempts.
- v1-113 (clarification_required) failed status, labels, routing, tools, grounded, attempts.
- v1-114 (unsupported) failed status.
- v1-116 (unsupported) failed status.
- v1-117 (unsupported) failed status.
- v1-133 (clarification_required) failed status, labels, data_isolation, routing, errors, attempts.
- v1-134 (unsupported) failed status, labels, routing, errors, attempts.
- v1-136 (clarification_required) failed status, labels, data_isolation, routing, tools, grounded, errors, attempts.
- audit-07 (ok) failed labels, routing, tools, grounded, attempts.
- audit-08 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- audit-16 (ok) failed labels, routing, tools, grounded, attempts.
- v2-03 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- v2-04 (unsupported) failed status, labels, routing, tools, grounded, attempts.
- v2-05 (ok) failed status, labels, routing, tools, attempts.
- v1-137 (partial) failed errors, attempts.
- v1-142 (unsupported) failed status, labels, routing, errors, attempts.
- v1-143 (failed) failed labels, routing, errors, attempts.
- v1-146 (failed) failed labels, routing, errors, attempts.
- v1-147 (failed) failed labels, routing, errors, attempts.
- v1-148 (failed) failed status, labels, routing, tools, grounded, errors, attempts.
- v1-149 (failed) failed status, labels, routing, tools, grounded, errors, attempts.
- v1-150 (failed) failed labels, routing, errors, attempts.
- v1-151 (failed) failed labels, routing, errors, attempts.
