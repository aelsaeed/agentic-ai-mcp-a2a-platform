# Harbor benchmark

Model **offline**. Topology **local client against the five-container Compose stack**.

Values show repetition median [minimum–maximum]. Latency and throughput are rounded for display.
Open-loop latency starts at scheduled arrival, including local queueing.

- recorded_at_utc = 2026-11-29T20:51:46+00:00
- os = Windows 11 10.0.26300
- architecture = AMD64
- python = 3.12.16
- implementation = cpython
- logical_cpu_count = 20
- processor = Intel Core i9-12900H, 32 GiB RAM

| Workload | Load | P50 ms | P95 ms | P99 ms | Requests/s | Error rate |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| single | 1 closed | 24 [21–24] | 28 [27–29] | 36 [32–101] | 42 [40–46] | 0 [0–0]% |
| single | 16 closed | 246 [224–302] | 375 [282–388] | 382 [294–398] | 60 [56–72] | 0 [0–0]% |
| multi | 1 closed | 34 [33–37] | 46 [42–51] | 92 [57–132] | 27 [25–30] | 0 [0–0]% |
| multi | 16 closed | 340 [331–369] | 632 [492–734] | 640 [510–756] | 40 [36–44] | 0 [0–0]% |
| single | 20/s open | 31 [27–32] | 49 [44–53] | 112 [52–138] | 20 [20–20] | 0 [0–0]% |
| single | 50/s open | 20 [17–22] | 61 [49–139] | 92 [64–164] | 50 [49–50] | 0 [0–0]% |
| multi | 20/s open | 31 [30–38] | 55 [49–102] | 118 [56–150] | 20 [20–20] | 0 [0–0]% |
| multi | 50/s open | 91 [63–130] | 173 [103–225] | 188 [112–279] | 48 [45–48] | 0 [0–0]% |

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

- mean_mcp_server_http_ms = 8.39
- mean_mcp_tool_ms = 6.67
- mean_sqlite_ms = 1.58
- mcp_http_requests_per_tool = 1
