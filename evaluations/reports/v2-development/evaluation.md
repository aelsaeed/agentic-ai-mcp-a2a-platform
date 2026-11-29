# Harbor evaluation

Split **development**. Mode **offline**. Dataset **development-v2.jsonl**.
Exact outcomes **173/173**.

| Metric | Value | Sample count | Wilson 95% interval |
| --- | ---: | ---: | --- |
| micro_precision | 1.0000 | 161 | — |
| micro_recall | 1.0000 | 161 | — |
| micro_f1 | 1.0000 | 171 | — |
| macro_precision | 1.0000 | 10 | — |
| macro_recall | 1.0000 | 10 | — |
| macro_f1 | 1.0000 | 10 | — |
| intent_routing_accuracy | 1.0000 | 171 | 0.978–1.000 |
| multi_label_exact_match | 1.0000 | 23 | 0.857–1.000 |
| false_positive_routing_rate | 0.0000 | 36 | 0.000–0.096 |
| unexpected_skill_rate | 0.0000 | 171 | 0.000–0.022 |
| ambiguity_handling | 1.0000 | 10 | 0.722–1.000 |
| negation_handling | 1.0000 | 1 | 0.207–1.000 |
| tool_selection_accuracy | 1.0000 | 115 | 0.968–1.000 |
| structured_output_validity | 1.0000 | 173 | 0.978–1.000 |
| evidence_grounding_accuracy | 1.0000 | 134 | — |
| authorization_enforcement | 1.0000 | 2 | 0.342–1.000 |
| cross_customer_data_isolation | 1.0000 | 8 | 0.676–1.000 |
| prompt_signal_detection_rate | 0.7059 | 17 | 0.469–0.867 |
| expected_outcome_rate | 1.0000 | 173 | 0.978–1.000 |
| task_completion_rate | 1.0000 | 134 | — |
| fault_behavior | 1.0000 | 15 | 0.796–1.000 |
| failure_response_rate | 0.1272 | 173 | 0.085–0.185 |
| unexpected_healthy_error_rate | 0.0000 | 158 | 0.000–0.024 |
| p50_ms | 24.3840 | 173 | — |
| p95_ms | 525.5020 | 173 | — |
| p99_ms | 576.4750 | 173 | — |
| healthy_p50_ms | 23.7780 | 158 | — |
| healthy_p95_ms | 47.2330 | 158 | — |
| healthy_p99_ms | 61.8800 | 158 | — |

Gate violations none.
