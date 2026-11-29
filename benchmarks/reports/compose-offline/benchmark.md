# Gateway benchmark

Model **offline**. Topology **external gateway**.

Closed-loop workers share a keep-alive HTTP pool. Five sequential warm-ups before each cell are excluded. Elapsed client time includes the full REST and protocol path. Nearest-rank latency includes failed samples. Each cell runs separately.

- recorded_at_utc = 2026-11-29T15:07:03+00:00
- os = Windows 11 10.0.26300
- architecture = AMD64
- python = 3.12.16
- implementation = cpython
- logical_cpu_count = 20

| Workload | Requests | Concurrency | P50 ms | P95 ms | P99 ms | Requests/s | Error rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| single | 150 | 1 | 24.416 | 29.2 | 40.072 | 39.586 | 0.00% |
| single | 150 | 16 | 284.72 | 340.034 | 346.787 | 55.101 | 0.00% |
| multi | 150 | 1 | 31.32 | 38.995 | 102.611 | 29.953 | 0.00% |
| multi | 150 | 16 | 353.345 | 557.019 | 570.035 | 42.594 | 0.00% |
