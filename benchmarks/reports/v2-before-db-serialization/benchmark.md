# Harbor benchmark

Model **offline**. Topology **local client against the five-container Compose stack**.

Values show repetition median [minimum–maximum]. Latency and throughput are rounded for display.
Open-loop latency starts at scheduled arrival, including local queueing.

- recorded_at_utc = 2026-11-29T20:47:26+00:00
- os = Windows 11 10.0.26300
- architecture = AMD64
- python = 3.12.16
- implementation = cpython
- logical_cpu_count = 20
- processor = Intel Core i9-12900H, 32 GiB RAM

| Workload | Load | P50 ms | P95 ms | P99 ms | Requests/s | Error rate |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| single | 1 closed | 16 [15–16] | 20 [17–28] | 28 [23–77] | 60 [54–64] | 0 [0–0]% |
| single | 16 closed | 168 [148–192] | 244 [222–255] | 250 [228–260] | 88 [82–104] | 3 [0–12]% |
| multi | 1 closed | 26 [23–28] | 35 [29–43] | 73 [38–98] | 36 [33–40] | 0 [0–0]% |
| multi | 16 closed | 266 [255–324] | 393 [354–530] | 397 [357–535] | 54 [47–63] | 10 [3–12]% |
| single | 20/s open | 28 [27–31] | 41 [40–57] | 49 [45–143] | 20 [20–20] | 0 [0–0]% |
| single | 50/s open | 23 [20–55] | 100 [44–190] | 136 [61–210] | 50 [48–50] | 0 [0–3]% |
| multi | 20/s open | 39 [37–42] | 63 [57–166] | 76 [69–267] | 20 [20–20] | 0 [0–0]% |
| multi | 50/s open | 400 [144–447] | 619 [180–700] | 646 [195–723] | 37 [34–47] | 3 [0–12]% |

## Compose resource samples

| Service | Samples | Median CPU % | Peak CPU % | Peak MiB |
| --- | ---: | ---: | ---: | ---: |
| accounts | 19 | 53 | 126 | 100 |
| gateway | 19 | 37 | 97 | 94 |
| jaeger | 19 | 0 | 4 | 49 |
| mcp | 19 | 36 | 81 | 82 |
| payments | 19 | 34 | 114 | 99 |
| prometheus | 19 | 0 | 0 | 38 |
| support | 19 | 30 | 101 | 93 |

## Cumulative metrics on the measured stack

- mean_mcp_server_http_ms = 7.42
- mean_mcp_tool_ms = 5.88
- mean_sqlite_ms = 1.32
- mcp_http_requests_per_tool = 1.01
