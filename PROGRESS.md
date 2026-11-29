# Implementation progress

| Milestone | Status | Evidence and decisions |
| --- | --- | --- |
| 1. Research and design | In progress | Reviewed A2A 1.0 and MCP 2026-07-28 specifications and official stable Python releases. Target A2A SDK 1.3.1 and MCP SDK 2.3.0, with Python 3.12 as the baseline. |
| 2. Protocol services | Next | Stand up three A2A JSON-RPC services and an MCP Streamable HTTP service, then test from SDK clients over TCP. |
| 3. Orchestration | Planned | Build a FastAPI gateway, typed route planning, parallel fan-out and deterministic rendering. Optional OpenAI-compatible inference proposes intent labels only. |
| 4. Reliability and security | Planned | Bound each request. Authenticate customer and service hops, isolate data at SQL queries, index tasks by tenant and propagate trace context. |
| 5. Evaluation | Planned | Author versioned scenarios, validate grounded facts and fault behavior, and enforce deterministic gates. |
| 6. Quality and performance | Planned | Exercise real wire paths, lifecycle and failure tests. Measure latency and throughput and run quality gates in CI. |
| 7. Developer workflow | Planned | Provide a cross-platform process runner, Compose, CLI, operational docs and architecture decisions. |
| 8. Self-review | Planned | Review security and resilience boundaries, rerun acceptance checks and document residual risks. |

## Initial decisions

- Keep the orchestration graph in typed Python. The workflow has one planning pass and one fan-out/fan-in cycle.
- Keep each domain independently deployable. A single shared domain runtime instantiates a different skill set and service identity for each deployment.
- Use an immutable synthetic SQLite seed, integer money amounts and structured evidence results. Keep the model away from records and executable arguments.
- Use gateway-owned request budgets and one retry layer. Keep domain task cancellation and MCP call cleanup explicit.

## Official references

- [A2A specification](https://a2a-protocol.org/v1.0.0/specification/)
- [A2A Python SDK v1.3.1](https://github.com/a2aproject/a2a-python/releases/tag/v1.3.1)
- [MCP specification](https://modelcontextprotocol.io/specification/2026-07-28)
- [MCP Python SDK v2.3.0](https://github.com/modelcontextprotocol/python-sdk/releases/tag/v2.3.0)
