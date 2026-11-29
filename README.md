# Agentic AI MCP/A2A Platform

Harbor is an independent, synthetic-data reference implementation for a read-only financial-services assistant. A customer can request account, payment and support information in one call. The gateway discovers and delegates skills over A2A, and agents retrieve typed evidence over MCP. The default mode runs locally through both real protocols with no model endpoint, API key or GPU.

The engineering problem is preserving ownership, deadlines and evidence across agent and tool boundaries. Harbor carries verified identity and a request deadline between services, validates every artifact and preserves successful results when one domain is unavailable.

```mermaid
flowchart LR
    C[Client] -->|REST| G[FastAPI gateway]
    G -->|A2A 1.0| A[Accounts agent]
    G -->|A2A 1.0| P[Payments agent]
    G -->|A2A 1.0| S[Support agent]
    A -->|MCP Streamable HTTP| M[MCP tool server]
    P -->|MCP Streamable HTTP| M
    S -->|MCP Streamable HTTP| M
    M --> D[(Synthetic SQLite)]
```

**A2A** is the delegation boundary. Agent Cards advertise skills, and JSON-RPC plus SSE exposes working, completed and canceled task states. **MCP** is the tool boundary. The server provides role-scoped discovery and invocation of read-only data tools. See the [request sequence](docs/architecture.md) and [protocol contracts](docs/protocol-interoperability.md).

## Run locally

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run the following in the checkout. The commands work in Bash and PowerShell.

```sh
uv sync --locked
uv run --locked flagship up
```

In a second terminal:

```sh
uv run --locked flagship demo
uv run --locked flagship demo --prompt "Show my spending and payment limits"
```

The default demo returns the available balance for the signed-in customer, the status of synthetic payment `PM-1001`, and the card replacement policy. The result includes the selected skills, evidence tools, A2A task IDs, correlation ID and trace ID. The REST schema is available at [localhost:8090/docs](http://127.0.0.1:8090/docs) while the gateway is running. Press Ctrl+C to stop the stack.

Docker Compose runs each service in a separate container. Use `docker compose up -d --build --wait` and the same demo command. Stop it with `docker compose down`. See [deployment](docs/deployment.md) for per-service configuration and the optional OpenAI-compatible model adapter.

## Behavior under failure

The gateway decomposes requests, fans out by discovered skill, and aggregates typed results. It owns admission, attempt timeouts and bounded transient retries. It never redispatches a task after observing acceptance. Signed deadlines and best-effort cancellation bound downstream work.

Customer scope comes from verified credentials. Agents have different MCP tool allowlists, and the store requires an owner predicate for each private record. The classifier proposes skill labels. Argument binding, authorization and evidence remain server-side. See [reliability](docs/reliability.md), the [threat model](docs/threat-model.md) and the [architecture decisions](docs/adr/README.md).

## Measured evidence

- **Tests.** 33 passed on Windows and in a Linux container. Every core module passed the combined 85% line-and-branch coverage gate. The minimum measured coverage was 88.48%. [Coverage report](evaluations/reports/core-coverage.md)
- **Offline evaluation.** 151 of 151 scenarios passed. Skills, domain selection, tool selection, grounded facts, isolation checks and fault behavior met the configured deterministic gates. The dataset includes deliberate errors and partial outcomes. [Evaluation report](evaluations/reports/offline/evaluation.md)
- **Benchmark.** 600 measured requests with zero errors. At concurrency 1, P95 was 29.2 ms for a single agent and 39.0 ms for three agents. At concurrency 16, P95 was 340.0 ms and 557.0 ms, respectively. [Benchmark report](benchmarks/reports/compose-offline/benchmark.md)
- **Observability.** A Compose demo produced a linked trace across the gateway, all three agents and MCP. Prometheus scraped all five services. [Trace evidence](evaluations/reports/trace-demo.json)

```sh
uv run --locked pytest
uv run --locked flagship evaluate
uv run --locked flagship benchmark
```

The published evidence in this checkout measures deterministic offline inference. For opt-in real-model evaluation and benchmark interpretation, see [evaluation and benchmark methodology](docs/evaluation.md).

## Inspect a distributed request

```sh
docker compose -f docker-compose.yml -f infrastructure/observability.compose.yml up -d --build --wait
uv run --locked python scripts/trace_demo.py
```

Use the returned ID to inspect the request in Jaeger. Follow the same correlation ID in service logs and use Prometheus to examine request, routing, retry and tool metrics. [Observability walkthrough](docs/observability.md)

## Repository map

| Path | Responsibility |
| --- | --- |
| `src/flagship/orchestrator`, `agents`, `mcp_server` | Gateway, independent agent runtime and synthetic data service |
| `src/flagship/protocols` | Official SDK clients and contract checks |
| `src/flagship/policies.py`, `security.py`, `model_providers.py` | Request policies, trust boundaries and model adapter |
| `tests`, `evaluations`, `benchmarks` | Regression tests, golden dataset and measured reports |
| `docs`, `infrastructure`, `.github/workflows` | Decisions, deployment and quality gates |

Python 3.12, FastAPI, Pydantic, the official A2A and MCP Python SDKs, SQLite, OpenTelemetry, Prometheus, pytest, Ruff, mypy, uv and Docker Compose make up the stack.

## Production readiness

Customer and task state are local fixtures. Deploying this architecture with real data would require customer and workload identity, mTLS, shared task and event storage, data governance, capacity planning and tested recovery. The classifier has a bounded English vocabulary, and the OpenAI-compatible adapter has contract coverage. The repository documents the additional validation needed for real-model and production use. [Limitations and roadmap](docs/limitations.md)

[MIT license](LICENSE) · [Contribution guide](CONTRIBUTING.md) · [Security policy](SECURITY.md)
