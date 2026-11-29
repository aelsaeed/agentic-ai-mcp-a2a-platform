# Historical V1 architecture and quality self-review

This snapshot records the checks for baseline `8f3767c`. See the [V2 remediation matrix](remediation.md) for current evidence.

## Validation

| Acceptance area | Evidence |
| --- | --- |
| Reproducible installation | Committed uv lockfile and digest-pinned Python, uv, Jaeger and Prometheus container images |
| Offline protocol path | TCP tests and native/Compose demos exercised REST, A2A JSON-RPC plus SSE, MCP Streamable HTTP and SQLite |
| Security regression | Scoped tool listing and execution, ownership-aware task listing/get/cancel, wrong-customer SQL reads, invalid credentials and body validation |
| Resilience | Transient retry, deadline, cancellation, missing agent, MCP failure and partial-result scenarios |
| Evaluation release gates | 151 independent scenarios and machine-readable results |
| Performance evidence | End-to-end Compose benchmark with 600 measured requests |
| Distributed tracing | Live Jaeger request with five services, three tool parent links and five Prometheus targets |
| Quality and supply chain | Ruff, strict mypy, combined line/branch gates, dependency audit and Git history scan |

[Coverage](../evaluations/reports/core-coverage.md) · [Evaluation](../evaluations/reports/offline/evaluation.md) · [Benchmark](../benchmarks/reports/compose-offline/benchmark.md) · [Trace evidence](../evaluations/reports/trace-demo.json)

## Findings addressed

- A2A task identity needed to come from authenticated server context. A wire test verifies that specifying another customer's tenant field does not grant access or cancel authority.
- Agent Cards are discovery data. The gateway now validates the advertised interface against the configured origin before sending a signed credential, and rejects artifacts whose task, type or tool does not match the request.
- MCP tools needed closed schemas and role-filtered discovery. Tests exercise extra fields, invalid arguments, disallowed tools and schema-invalid store output over the SDK.
- MCP's transport and metadata tracing can produce competing parent contexts. An explicit HTTP request context and a five-service trace test verify that tool spans are children of the server RPC span.
- The initial HTTPX2 version had known advisories. The locked version was upgraded and the Python dependency scan was rerun cleanly.

## Open items

Hosted GitHub Actions will run when the repository is published. The Windows host and Linux container validate the test suite locally. Real inference, cross-language interoperability, shared task state and production identity remain follow-up work. See the [production roadmap](limitations.md).
