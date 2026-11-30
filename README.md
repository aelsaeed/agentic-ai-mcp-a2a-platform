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

### Independent held-out result for the previous candidate

An independent review scored the frozen V2 candidate `da77449`, **not the current code**, on **190** reviewer-authored scenarios. 127 of them were semantic.

| V2 `da77449`, 127 semantic cases | Deterministic | Local Qwen 2.5 3B Q4_K_M |
| --- | ---: | ---: |
| Exact outcome | **65%** (83) | **72%** (92, both runs) |
| Intent routing | 0.75 | 0.80–0.81 |
| Tool selection, gate 0.85 | 0.67 ❌ | 0.71–0.72 ❌ |
| Evidence grounding, gate 0.90 | 0.78 ❌ | 0.73–0.74 ❌ |
| Multi-step comparisons | outside the contract | **3/10** |

Full-response replays of every authenticated prompt found **no foreign customer records** in either mode. The review rated V2 7.2/10, MINOR REMEDIATION REQUIRED.

That review ran in the same working session that later performed the V2.1 remediation, and it saw case-level failures. **The set is no longer held out**, and V2.1 needs a fresh independent evaluation. [Independent review summary and caveats](docs/independent-review-v2.md)

### V2.1 candidate (not independently evaluated)

V2.1 replaces keyword activation in model mode with a closed semantic plan. Trusted code enforces how the plan is used. These are results on known splits, not held-out evidence:

- **Development, deterministic:** **173/173**.
- **Validation (51 cases, seen during development), local Qwen, 3 runs:** **43/51** in every run, against 42/51 for V2 under the same model and settings. Intent routing 0.88, tool selection 0.861 (passes 0.85), grounding 0.875 (still fails 0.90).
- **Validation, deterministic:** 31/51, failing the routing, F1, tool and grounding gates.
- **Development, model mode:** 118/173, against 119/173 for V2.
- **Failure taxonomy:** in model mode, almost every failure is semantic routing. No failure came from wrong tool arguments or an invented fact.
- **Latency cost:** the separate planning call adds about 0.8 s median latency.
- **Provider smoke:** 9/10. A comparison phrased without keywords completed, and one did not. A third-party private request asked for clarification.

[Scorecards](docs/final-review.md#v21-candidate) · [Evaluation protocol](docs/evaluation.md) · [Local model setup](docs/deployment.md#local-model) · [Benchmark method](docs/benchmarking.md)

## Where this stops

Harbor uses synthetic records, single-process replay and task stores, and local observability. Internet-facing deployment requires managed customer/workload identities, TLS, distributed replay controls, task persistence, data governance and recovery drills. The hosted GitHub workflow has yet to execute. [Architecture decisions](docs/adr/README.md) · [Remediation matrix](docs/remediation.md) · [Final review candidate](docs/final-review.md) · [Production roadmap](docs/limitations.md)

[MIT license](LICENSE) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)
