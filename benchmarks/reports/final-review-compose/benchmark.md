# Harbor benchmark

Model **offline**. Topology **local client against the five-container Compose stack**.

Values show repetition median [minimum–maximum]. Latency is rounded to whole milliseconds. Rates show one decimal place.
Open-loop latency starts at scheduled arrival, including local queueing.

- recorded_at_utc = 2026-11-30T07:47:19+00:00
- os = Windows 11 10.0.26300
- architecture = AMD64
- python = 3.12.16
- implementation = cpython
- logical_cpu_count = 20
- processor = Intel Core i9-12900H, 32 GiB RAM

| Workload | Load | P50 ms | P95 ms | P99 ms | Requests/s | Error rate |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| single | 1 closed | 15 [14–16] | 18 [16–26] | 28 [17–61] | 62.0 [61.4–69.7] | 0.0 [0.0–0.0]% |
| single | 16 closed | 187 [154–189] | 224 [209–257] | 231 [214–259] | 89.0 [81.7–98.9] | 0.0 [0.0–0.0]% |
| multi | 1 closed | 27 [24–28] | 34 [27–37] | 68 [37–82] | 35.3 [33.1–41.2] | 0.0 [0.0–0.0]% |
| multi | 16 closed | 307 [292–314] | 412 [345–576] | 416 [354–580] | 48.0 [44.4–53.7] | 0.0 [0.0–0.0]% |
| single | 20/s open | 29 [27–29] | 40 [38–50] | 52 [45–101] | 20.1 [20.1–20.3] | 0.0 [0.0–0.0]% |
| single | 50/s open | 22 [17–29] | 48 [41–79] | 65 [56–98] | 50.0 [49.3–50.6] | 0.0 [0.0–0.0]% |
| multi | 20/s open | 31 [29–37] | 52 [49–66] | 97 [54–116] | 20.1 [20.0–20.3] | 0.0 [0.0–0.0]% |
| multi | 50/s open | 185 [96–487] | 333 [178–553] | 395 [197–571] | 46.8 [37.0–48.6] | 0.0 [0.0–0.0]% |

## Compose resource samples

| Service | Samples | Median CPU % | Peak CPU % | Peak MiB |
| --- | ---: | ---: | ---: | ---: |
| accounts | 19 | 59 | 79 | 99 |
| gateway | 19 | 40 | 118 | 105 |
| jaeger | 19 | 0 | 1 | 44 |
| mcp | 19 | 37 | 53 | 84 |
| payments | 19 | 24 | 96 | 86 |
| prometheus | 19 | 0 | 0 | 34 |
| support | 19 | 31 | 79 | 95 |

## Cumulative metrics on the measured stack

- mean_mcp_server_http_ms = 7.24
- mean_mcp_tool_ms = 5.75
- mean_sqlite_ms = 1.24
- mcp_http_requests_per_tool = 1
