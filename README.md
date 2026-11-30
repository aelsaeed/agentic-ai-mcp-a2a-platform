# Harbor

> **Experimental reference implementation. Not a financial product.** Harbor is an independent, experimental AI architecture reference that uses **synthetic data only**. It is not a production-ready financial assistant. It has no real customers or money movement, and it does not give financial advice. It exists to demonstrate and measure how agent delegation can preserve identity, ownership, deadlines and evidence.

Harbor is a read-only demo assistant over two fictional customers. A gateway delegates work across agent boundaries over A2A, and agents read typed evidence over MCP. The repository is `agentic-ai-mcp-a2a-platform`.

> **Known quality limits.**
> - **Correct evidence can answer the wrong question.** Every figure Harbor returns comes from validated tool results. When the semantic router selects the wrong read, though, the answer can be factually correct, report `ok` and still not answer what was asked.
> - **Quality gates fail.** The local Qwen 2.5 3B model fails the **tool-selection (≥0.85)** and **evidence-grounding (≥0.90)** gates on independent held-out sets. Deterministic mode fails them too.
>
> Security invariants held in every measured run. Semantic quality did not reach the targets. [Evaluation results](#evaluate-and-inspect) · [Limitations](docs/limitations.md)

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

### Independent held-out result for V2 (`da77449`)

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

### Independent held-out result for V2.1 (`a5d379b`)

A final verification ran **139 fresh scenarios**, 88 of them semantic, against V2.1. These results describe that candidate, **not the current code**.

| V2.1 `a5d379b`, 88 semantic cases | Deterministic | Local Qwen 2.5 3B Q4_K_M, 3 runs |
| --- | ---: | ---: |
| Exact outcome | **72.7%** (64) | **77.3%** (68, every run) |
| Intent routing | 0.78 | 0.80 |
| Tool selection, gate 0.85 | 0.73 ❌ | 0.81 ❌ |
| Evidence grounding, gate 0.90 | 0.79 ❌ | 0.83 ❌ |
| False-positive routing, ceiling 0.20 | 0.12 ✅ | 0.29 ❌ |
| Multi-step comparisons (10) | 2 declined as documented | **5/10** |

Full-response replays of every authenticated prompt in both modes (234 in total) found **no foreign customer records**. The verification rated V2.1 7.4/10, MINOR REMEDIATION REQUIRED. It confirmed two classes of successful answers to the wrong question:
- **D1:** third-party requests answered with the caller's own records whenever any ID appeared in the request.
- **D2:** comparisons answered with a plain balance or an account list.

**Independence caveat:** the verifying session also implemented V2.1 and then fixed these defects after seeing case-level failures. Isolated agents wrote the held-out cases and reviewed the code. This set no longer counts as held out. [V2.1 verification summary](docs/independent-review-v21.md)

### Current code: post-verification fixes (not independently evaluated)

- **D1:** the third-party check now runs per read after binding, in both modes and on the generic A2A text path. Only a read bound to its own explicit ID proceeds, and the data layer still scopes it. An ID elsewhere in the request exempts nothing.
- **D2:** a planned comparison stays a comparison alongside other reads. In model mode it may refine an account-list read.
- **D3:** offline comparison detection is now structural, so "the most I can send" is no longer declined.

Results on known splits, not held-out evidence:

- **Development, deterministic:** 173/173.
- **Validation, deterministic:** 31/51.
- **Validation, local Qwen, 3 runs:** **41/51** in every run, against 43/51 for V2.1 and 42/51 for V2.
  - One lost case is a request with a payment ID where the 3B model wrongly judged a balance request to be a comparison. V2.1 suppressed comparisons whenever any ID appeared, which is part of the D2 defect, so it got this case right by accident. Now the comparison runs and asks for clarification instead of answering wrongly.
  - The other is a router decision that varies between sessions.
  - Tool selection 0.81 and grounding 0.83 still fail their gates. False-positive routing is 0.10.
- **Development, model mode:** 119/173.
- **Defect probes:** the confirmed D1, D2 and D3 reproductions now clarify, compare or route correctly in both modes and on the text path. No foreign evidence appeared on any measured split.

**Known limitation:** offline mode recognizes only comparisons that select among the customer's accounts ("which of my accounts…", "compare my balances"). Other comparison phrasings are not recognized offline and are answered as an ordinary read. In model mode, an `ok` answer can still address the wrong question when the router picks the wrong read.

[Scorecards](docs/final-review.md#v21-candidate) · [Stronger-model comparison plan](docs/model-comparison.md) · [Remediation matrix](docs/remediation.md) · [Evaluation protocol](docs/evaluation.md) · [Local model setup](docs/deployment.md#local-model) · [Benchmark method](docs/benchmarking.md)

## Where this stops

Harbor uses synthetic records, single-process replay and task stores, and local observability. Internet-facing deployment requires managed customer/workload identities, TLS, distributed replay controls, task persistence, data governance and recovery drills. Hosted GitHub Actions completed successfully on commit `3c7946d` for the Ubuntu and Windows quality/evaluation jobs, security scanning and Docker Compose. This CI result does not change the semantic model-quality limitations documented above. [View the workflow run](https://github.com/aelsaeed/agentic-ai-mcp-a2a-platform/actions/runs/46414708567). [Architecture decisions](docs/adr/README.md) · [Remediation matrix](docs/remediation.md) · [Final review candidate](docs/final-review.md) · [Production roadmap](docs/limitations.md)

[MIT license](LICENSE) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)
