# Harbor benchmarks

Run against the secured Compose stack with the observability overlay. Start on a fresh stack so the cumulative profile reflects the intended measurement period. Keep other load idle. Measure from a separate load generator for production sizing.

```sh
uv run --locked harbor keys
docker compose --env-file .flagship/identity/compose.env -f docker-compose.yml -f infrastructure/observability.compose.yml up -d --build --wait
uv run --locked harbor benchmark --url http://127.0.0.1:8090 --requests 60 --concurrency 16 --rate 20 --rate 50 --repetitions 5 --warmups 4 --docker-project flagship --prometheus-url http://127.0.0.1:9090 --output .flagship/bench-v2
```

Reuse existing credentials where present. For a local smoke benchmark without Docker, omit the URL, Docker and Prometheus arguments. The native runner starts loopback services. Both modes use real A2A and MCP transport. In secured mode the CLI reads customer and metrics credentials from the generated directory. Supply separate approved credentials when testing a different deployment.

## Method

Each workload and load setting gets at least five time-window repetitions with a fresh HTTP client and a warm-up before each. Server processes and their caches remain active across repetitions. The report retains each measurement and presents medians and full minimum–maximum spread. Throughput counts completed attempts including errors.

Closed-loop workers send a new request after receiving a response. Open-loop workers schedule requests at a constant rate independently of completion. Open-loop latency starts at scheduled arrival and includes waiting for the client's finite dispatch slots. The report records dispatch delay separately. End-to-end latency includes both protocols. Compare P50, P95 and P99 alongside error counts and achieved rate.

Docker sampling records per-container CPU and memory during the run. Prometheus counters on a freshly created stack reveal MCP server wall time, individual tool time and actual SQLite worker execution time. These are observations from one host and support a bottleneck hypothesis. They do not isolate every scheduler, Python, HTTP, TLS or container overhead.

For a real-provider benchmark, configure the endpoint and an appropriate timeout before running the benchmark. Use separate reports and workload labels. A small sample on local CPU characterizes that provider setup only.

## Observed results

The Windows client drove Linux Compose services on an Intel Core i9-12900H workstation. The first V2 sweep returned 60 errors in 2,400 measured requests. Logs showed transient tool failures and record misses while worker threads shared one SQLite connection. The same sweep after serializing cursor access returned zero errors. Interleaved owner and foreign reads also passed a wire regression.

The corrected run measured median P95 of 28 ms for one domain and 46 ms for three domains at concurrency 1. At concurrency 16 those figures were 375 ms and 632 ms. The 50/s open-loop three-domain cell achieved a median 48 requests/s with P95 173 ms. The comparable earlier cell observed 37 requests/s, P95 619 ms and 13 errors. The corrected closed-loop cells had lower throughput and higher tail latency in this run. These results support the correctness fix and expose a throughput trade-off.

The corrected cumulative profile measured approximately 1.001 MCP HTTP requests per tool execution. MCP HTTP averaged 8.39 ms and the worker section for SQLite-backed reads averaged 1.58 ms. The worker measurement includes cursor-lock wait and mapping, so it is an upper bound on SQL execution alone. CPU and scheduling overhead outside SQL warrant further profiling. V1's single-observation result remains historical.

The local provider smoke benchmark used five one-request repetitions per workload after warm-up. After restricting the Accounts loop to explicit comparisons, ordinary semantic-router reads completed 10 of 10 samples with median observed latency of 1.29 s for one domain and 2.11 s for three domains. The earlier unscoped workflow returned clarification for all ten measured requests. These sparse samples describe a local CPU setup. The separate multi-step provider demo measures the comparison workflow.

[V2 Compose benchmark](../benchmarks/reports/v2-compose/benchmark.md) · [Before SQLite serialization](../benchmarks/reports/v2-before-db-serialization/benchmark.md) · [Provider benchmark](../benchmarks/reports/v2-provider-smoke/benchmark.md) · [Earlier provider attempt](../benchmarks/reports/v2-provider-unscoped/benchmark.md) · [Historical V1 benchmark](../benchmarks/reports/compose-offline/benchmark.md)

## Final review run

The final secured Compose run used the same eight cells, five repetitions, 60 measured requests and four warm-ups per repetition. It completed 2,400 measured requests with zero errors. At closed-loop concurrency 1, median P95 was 18 ms for one domain and 34 ms for three domains. At concurrency 16, those values were 224 ms and 412 ms. Three-domain open-loop at 50 scheduled requests/s had a median P95 of 333 ms and achieved 46.8 requests/s. Closed-loop tails were lower than the earlier V2 run and this open-loop tail was higher. The runs describe one workstation.

The separate local Qwen timing smoke completed ten requests across two five-repetition cells. At concurrency 1, median ordinary-read latency was 1.44 seconds for one domain and 1.58 seconds for three domains. The provider comparison workflow took 10.62 seconds in the targeted smoke. With the local model environment from the deployment guide, reproduce the small timing smoke with the following command.

```sh
uv run --locked harbor benchmark --requests 1 --concurrency 1 --repetitions 5 --warmups 1 --output .flagship/bench-provider
```

[Final Compose data and resources](../benchmarks/reports/final-review-compose/benchmark.md) · [Final real-model samples](../benchmarks/reports/final-review-model/benchmark.md) · [Comparison workflow evidence](../evaluations/reports/final-review/provider-smoke.json)
