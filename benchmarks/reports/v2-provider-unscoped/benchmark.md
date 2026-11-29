# Harbor benchmark

Model **openai**. Topology **five loopback listeners in one process**.

Values show repetition median [minimum–maximum]. Latency is rounded to whole milliseconds. Rates show one decimal place.
Open-loop latency starts at scheduled arrival, including local queueing.

- architecture = AMD64
- implementation = cpython
- logical_cpu_count = 20
- os = Windows 11 10.0.26300
- processor = Qwen2.5-3B Q4_K_M, llama.cpp b12845 CPU, Intel Core i9-12900H
- python = 3.12.16
- recorded_at_utc = 2026-11-29T20:57:05+00:00

| Workload | Load | P50 ms | P95 ms | P99 ms | Requests/s | Error rate |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| single | 1 closed | 7106 [6907–7431] | 7106 [6907–7431] | 7106 [6907–7431] | 0.1 [0.1–0.1] | 100.0 [100.0–100.0]% |
| multi | 1 closed | 2637 [2229–2829] | 2637 [2229–2829] | 2637 [2229–2829] | 0.4 [0.4–0.4] | 100.0 [100.0–100.0]% |
