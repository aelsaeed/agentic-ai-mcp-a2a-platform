# Implementation progress

Validation date 29 November 2026.

| Milestone | Status | Evidence and decisions |
| --- | --- | --- |
| 1. Research and design | Complete | Verified A2A 1.0 and MCP 2026-07-28, selected official Python SDKs 1.3.1 and 2.3.0, and resolved the Python 3.12 uv lockfile. |
| 2. Protocol services | Complete | Three A2A Agent Cards, JSON-RPC, streamed task lifecycle and owner-scoped cancellation. Actual MCP Streamable HTTP and role-filtered SDK tool discovery and invocation. |
| 3. Orchestration | Complete | FastAPI gateway, typed planning, configurable policy, fan-out, aggregation, deterministic provider and an optional OpenAI-compatible provider. Verified the native and Compose demos. |
| 4. Reliability, security and telemetry | Complete | Signed link deadlines and identities, scoped SQL reads, bounded retries and task retention, partial outcomes, metrics and trace context. Captured a real Jaeger trace and five Prometheus targets. |
| 5. Evaluation | Complete | 151 hand-authored scenarios and all offline gates passed. JSON, Markdown and Prometheus evidence are checked in. |
| 6. Quality and performance | Complete | 33 tests passed on Windows and Linux. All 12 gated core modules cleared 85% combined line and branch coverage. Measured 600 Compose requests with zero errors. Added GitHub Actions release and security gates. |
| 7. Developer workflow and docs | Complete | README, ADRs, threat model, deployment guide, Makefile, examples, optional observability overlay, validation commands and MIT license. |
| 8. Architecture and quality self-review | Complete | Reviewed identity, data access, retry, cancellation, telemetry, configuration, and supply-chain boundaries. Windows audit found zero known advisories across 95 locked packages checked. Gitleaks found no secret matches in Git history. |

## Key decisions

- Typed Python owns one planning pass and one fan-out/fan-in cycle. The gateway owns the retry policy.
- A shared domain runtime instantiates separate A2A services, credentials and skill sets.
- Synthetic SQLite uses query-only access after seeding and integer money amounts.
- The optional model proposes labels. The rest of the system owns policy, tool arguments, authorization and evidence.
- This is a local repository. Hosted CI and provider-backed inference are unverified.

## Evidence

- [Core coverage](evaluations/reports/core-coverage.md)
- [Offline golden evaluation](evaluations/reports/offline/evaluation.md)
- [Compose benchmark](benchmarks/reports/compose-offline/benchmark.md)
- [Jaeger and Prometheus evidence](evaluations/reports/trace-demo.json)
- [Architecture and quality self-review](docs/review.md)

## Official references

- [A2A 1.0 specification](https://a2a-protocol.org/v1.0.0/specification/) and [SDK release 1.3.1](https://github.com/a2aproject/a2a-python/releases/tag/v1.3.1)
- [MCP 2026-07-28 specification](https://modelcontextprotocol.io/specification/2026-07-28) and [SDK release 2.3.0](https://github.com/modelcontextprotocol/python-sdk/releases/tag/v2.3.0)
