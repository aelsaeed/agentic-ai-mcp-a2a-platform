# Harbor

Harbor is a read-only, synthetic financial-services assistant. It demonstrates how a gateway can delegate work across agent boundaries while preserving customer ownership, deadlines, and evidence. The repository is `agentic-ai-mcp-a2a-platform`.

```mermaid
flowchart LR
    C[REST client] --> G[FastAPI gateway]
    B[Independent A2A client] -->|A2A JSON-RPC and SSE| A
    G --> R[Offline or semantic router]
    G -->|A2A JSON-RPC and SSE| A[Accounts]
    G -->|A2A JSON-RPC and SSE| P[Payments]
    G -->|A2A JSON-RPC and SSE| S[Support]
    A --> L[Optional Accounts reasoning loop]
    A -->|MCP Streamable HTTP| M[MCP data service]
    P -->|MCP Streamable HTTP| M
    S -->|MCP Streamable HTTP| M
    L --> M
    M --> D[(Synthetic SQLite)]
```

A2A carries delegation, task state, clarification, streaming and cancellation. MCP discovers and invokes scoped tools. The gateway owns parallel routing, retry and result aggregation. In model mode, the Accounts agent selects from live tool definitions, follows up on evidence and cites the typed facts it used. Trusted code binds customer identity, checks arguments and renders financial claims. Payments and Support are deterministic domain services. [Architecture](docs/architecture.md) · [Wire contracts](docs/protocol-interoperability.md)

## Run it

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run these commands from the checkout. Bash and PowerShell both work.

```sh
uv sync --locked
uv run --locked harbor up --demo
```

In a second terminal:

```sh
uv run --locked harbor demo --demo
uv run --locked harbor demo --demo --prompt "Don't show my balance, only my payment limits"
```

Demo mode uses loopback listeners and process-local signing keys. The `harbor keys` command generates per-service credentials for secured Compose. The stack exposes only the gateway to loopback and protects metrics and runtime configuration with a separate operator credential.

```sh
uv run --locked harbor keys
docker compose --env-file .flagship/identity/compose.env up -d --build --wait
uv run --locked harbor demo
docker compose --env-file .flagship/identity/compose.env down
```

[Deployment and OpenAI-compatible configuration](docs/deployment.md) · [Threat model](docs/threat-model.md)

## Evaluate and inspect

```sh
uv run --locked pytest
uv run --locked harbor evaluate --output .flagship/eval-development
uv run --locked harbor benchmark
```

V1 scored **151/151** on its co-developed regression suite and **4/16** on the audit's paraphrases. Those paraphrases are now part of the V2 development suite, which passed **173/173** offline on Windows and Linux. V2 reports routing and grounding alongside credential rejection, data-layer isolation and prompt-policy signals. Independent validation and held-out scores are pending. [V2 development report](evaluations/reports/v2-development/evaluation.md) · [Evaluation protocol](docs/evaluation.md) · [Dataset provenance](evaluations/datasets/README.md)

The secured Compose benchmark completed **2,400 requests with zero errors** across eight closed- and open-loop cells. Each cell ran five times with warm-up. The report includes median and spread, per-container resource measurements and an MCP/SQLite profile. [Measured benchmark](benchmarks/reports/v2-compose/benchmark.md) · [Benchmark method](docs/benchmarking.md) · [Trace walkthrough](docs/observability.md)

The OpenAI-compatible router and Accounts loop are opt-in. For account comparisons, the model can propose read-only calls and an evidence operation. The service validates arguments against scoped tools and renders results from returned records. A local Qwen run passed four provider smoke scenarios, including a three-call comparison that cited both balances in 10.63 seconds. [Provider evidence](evaluations/reports/v2-provider-demo.json) · [Provider reproduction](docs/deployment.md#local-model)

## Where this stops

Harbor uses synthetic records, single-process replay and task stores, and local observability. Internet-facing deployment requires managed customer/workload identities, TLS, distributed replay controls, task persistence, data governance and recovery drills. The hosted GitHub workflow has yet to execute. [Architecture decisions](docs/adr/README.md) · [Remediation matrix](docs/remediation.md) · [V2 delivery](docs/delivery-v2.md) · [Production roadmap](docs/limitations.md)

[MIT license](LICENSE) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)
