# Harbor benchmark

Model **openai**. Topology **five loopback listeners in one process**.

Values show repetition median [minimum–maximum]. Latency is rounded to whole milliseconds. Rates show one decimal place.
Open-loop latency starts at scheduled arrival, including local queueing.

- recorded_at_utc = 2026-11-30T07:43:21+00:00
- os = Windows 11 10.0.26300
- architecture = AMD64
- python = 3.12.16
- implementation = cpython
- logical_cpu_count = 20
- processor = Qwen2.5-3B-Instruct Q4_K_M, llama.cpp b12845, eight CPU threads, Intel Core i9-12900H

| Workload | Load | P50 ms | P95 ms | P99 ms | Requests/s | Error rate |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| single | 1 closed | 1442 [1381–1541] | 1442 [1381–1541] | 1442 [1381–1541] | 0.7 [0.6–0.7] | 0.0 [0.0–0.0]% |
| multi | 1 closed | 1583 [1396–1708] | 1583 [1396–1708] | 1583 [1396–1708] | 0.6 [0.6–0.7] | 0.0 [0.0–0.0]% |
