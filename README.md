# Harbor

Harbor is a read-only, synthetic financial-services assistant. It demonstrates how a gateway can delegate work across agent boundaries while preserving customer ownership, deadlines, and evidence. The repository is `agentic-ai-mcp-a2a-platform`.

```mermaid
flowchart LR
    C[REST or A2A client] --> G[FastAPI gateway]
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

Demo mode uses loopback listeners and process-local signing keys. Secured Compose generates per-service credentials, exposes only the gateway to loopback, and protects metrics and runtime configuration with a separate operator credential.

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

The original **151/151** result is frozen V1 development evidence. The audit's 16 paraphrases reproduced **4/16** on V1 and are now part of the V2 development suite. V2 reports routing and grounding separately from credential rejection, data-layer isolation and prompt-policy signals. Reviewers can run the same evaluator with their own validation or sealed held-out datasets. Harbor's maintainer has no independent V2 validation score to report. [Evaluation protocol](docs/evaluation.md) · [Dataset provenance](evaluations/datasets/README.md)

The benchmark measures five repetitions per load cell, reports median and spread, and distinguishes closed-loop concurrency from scheduled open-loop arrivals. The setup supports per-container resource sampling and an MCP/SQLite profile. [Benchmark method](docs/benchmarking.md) · [Trace walkthrough](docs/observability.md)

The OpenAI-compatible router and Accounts loop are opt-in. The model can propose read-only calls and an evidence operation. The service validates arguments against scoped tools and renders results from returned records. The development smoke harness records actual provider outcomes separately from offline regression. [Provider reproduction](docs/deployment.md#local-model)

## Where this stops

Harbor uses synthetic records, single-process replay and task stores, and local observability. Internet-facing deployment requires managed customer/workload identities, TLS, distributed replay controls, task persistence, data governance and recovery drills. The hosted GitHub workflow has yet to execute. [Architecture decisions](docs/adr/README.md) · [Remediation matrix](docs/remediation.md) · [Production roadmap](docs/limitations.md)

[MIT license](LICENSE) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)
