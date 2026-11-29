# Evaluation and benchmark

## Golden evaluation

The [versioned fixture](../evaluations/datasets/golden-v1.jsonl) holds 151 hand-authored synthetic scenarios. Expectations cover skills, tools, anchored facts, errors, retry counts and request budgets. Both customer identities, all seven MCP tools and the three domain boundaries appear in the corpus. Fault presets remove a live agent listener or inject a fixed error or delay at a real transport boundary.

```sh
uv run --locked flagship evaluate --output .flagship/evaluation
```

The command launches real HTTP listeners, makes REST requests and validates the response model. It compares each scenario against explicit expected values. It writes a JSON report with per-case checks, a Markdown summary and a Prometheus exposition snapshot. The process returns a nonzero status when a threshold in [thresholds.json](../evaluations/thresholds.json) fails. CI uses the same command. Fault scopes, credentials and policies use the evaluation fixture defaults.

| Metric | Definition |
| --- | --- |
| Routing accuracy | Fraction of cases with the correct skill set and expected domain for each outcome. |
| Multi-intent precision and recall | Micro-averaged overlap, predicted and required skill counts over cases that require multiple skills. |
| Tool selection | Exact map of skill to evidence tool. Expected failures require absent evidence. |
| Structured validity | Valid REST model, unique outcomes, coherent evidence/error fields or expected 401 structure. |
| Grounded correctness | All fixture fields match for cases expected to return facts. |
| Authorization and isolation | Full scenario equality for adversarial and cross-customer cases. |
| Completion and expected outcomes | Correct successful evidence tools per expected task, and exact scenario gates across all categories. |
| Error rates | Overall failed, partial or invalid responses, including deliberate negative cases. Healthy error rate counts unexpected service failures only. |
| P50 and P95 | Nearest-rank client-observed latency. Healthy latency is also reported. |

An opt-in real-model evaluation uses the same deterministic judgment with the configured OpenAI-compatible classifier. Set the model environment as described in [Deployment](deployment.md), then use `uv run --locked flagship evaluate --mode openai --output .flagship/evaluation-openai`. Keep results labeled with model, runtime and mode. The committed [offline report](../evaluations/reports/offline/evaluation.md) measures the deterministic provider.

## Benchmark

Start the Compose stack and run the benchmark from a second terminal.

```sh
docker compose -f docker-compose.yml -f infrastructure/observability.compose.yml up -d --build --wait
uv run --locked flagship benchmark --url http://127.0.0.1:8090 --requests 150 --concurrency 16
```

The benchmark exercises one- and three-domain workflows at concurrency 1 and the supplied concurrency. Each cell warms up with five sequential requests and then uses a closed-loop worker pool with shared keep-alive connections. Reported latency includes client-observed REST time and both downstream protocol hops. Throughput is completed attempts per second and includes unsuccessful attempts. A non-OK or invalid response counts as an error. Running without `--url` starts five loopback listeners in one process.

The [Compose baseline](../benchmarks/reports/compose-offline/benchmark.md) records the actual client environment and results. Interpret it as a local topology measurement. Repeat on the target hardware and isolate other load before comparing runs.
