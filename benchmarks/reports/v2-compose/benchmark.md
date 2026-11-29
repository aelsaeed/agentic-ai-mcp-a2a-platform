# Harbor benchmark

Model **offline**. Topology **local client against the five-container Compose stack**.

Values show repetition median [minimum–maximum]. Latency is rounded to whole milliseconds. Rates show one decimal place.
Open-loop latency starts at scheduled arrival, including local queueing.

- architecture = AMD64
- implementation = cpython
- logical_cpu_count = 20
- os = Windows 11 10.0.26300
- processor = Intel Core i9-12900H, 32 GiB RAM
- python = 3.12.16
- recorded_at_utc = 2026-11-29T20:51:46+00:00

| Workload | Load | P50 ms | P95 ms | P99 ms | Requests/s | Error rate |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| single | 1 closed | 24 [21–24] | 28 [27–29] | 36 [32–101] | 41.7 [39.9–45.6] | 0.0 [0.0–0.0]% |
| single | 16 closed | 246 [224–302] | 375 [282–388] | 382 [294–398] | 59.8 [55.6–72.4] | 0.0 [0.0–0.0]% |
| multi | 1 closed | 34 [33–37] | 46 [42–51] | 92 [57–132] | 26.7 [24.7–29.6] | 0.0 [0.0–0.0]% |
| multi | 16 closed | 340 [331–369] | 632 [492–734] | 640 [510–756] | 40.5 [36.0–43.8] | 0.0 [0.0–0.0]% |
| single | 20/s open | 31 [27–32] | 49 [44–53] | 112 [52–138] | 20.1 [20.0–20.3] | 0.0 [0.0–0.0]% |
| single | 50/s open | 20 [17–22] | 61 [49–139] | 92 [64–164] | 49.9 [48.8–50.3] | 0.0 [0.0–0.0]% |
| multi | 20/s open | 31 [30–38] | 55 [49–102] | 118 [56–150] | 20.2 [20.0–20.2] | 0.0 [0.0–0.0]% |
| multi | 50/s open | 91 [63–130] | 173 [103–225] | 188 [112–279] | 47.7 [44.7–48.1] | 0.0 [0.0–0.0]% |

## Compose resource samples

| Service | Samples | Median CPU % | Peak CPU % | Peak MiB |
| --- | ---: | ---: | ---: | ---: |
| accounts | 21 | 53 | 101 | 99 |
| gateway | 21 | 56 | 96 | 106 |
| jaeger | 21 | 0 | 1 | 46 |
| mcp | 21 | 27 | 69 | 86 |
| payments | 21 | 30 | 84 | 98 |
| prometheus | 21 | 0 | 0 | 39 |
| support | 21 | 32 | 98 | 97 |

## Cumulative metrics on the measured stack

- mcp_http_requests_per_tool = 1
- mean_mcp_server_http_ms = 8.39
- mean_mcp_tool_ms = 6.67
- mean_sqlite_ms = 1.58
