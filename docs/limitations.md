# Harbor limitations and production roadmap

## Demonstrated scope

- The platform uses two synthetic customers and a small USD-only fixture. It exposes read-only tools and intentionally omits money movement.
- A2A coverage targets version 1.0 JSON-RPC, including plain-text synchronous requests, streaming, an input-required continuation and owner-scoped cancellation. MCP coverage targets modern Streamable HTTP with the pinned SDK.
- Model mode adds semantic routing and bounded Accounts reasoning. The comparative workflow selects a read sequence and cites validated balances. The host computes the final amount and ordering. Payments and Support remain deterministic.
- Evaluation examples used for development carry no independent generalization claim. Held-out prompts wait for an external evaluator.
- The optional model and its nearby latency profile are deployment-specific. Small models can choose inadequate evidence, need correction, or fail within the budget. The benchmark's local offline load cells characterize orchestration on one workstation.
- The repository and validation are local. Hosted GitHub Actions is pending repository publication.

## Production work

1. Establish customer and workload identity, TLS, policy enforcement, rate limiting and an operational authorization perimeter.
2. Add secure secret rotation, coordinated replay handling, durable owner-scoped task state, cross-replica cancellation and restart tests.
3. Replace the fixture with governed read models backed by enforced tenant authorization, retention, monitoring and data lineage.
4. Measure latency and resilience across independent generator hosts, increase dataset language and task coverage, and validate against a fresh held-out test set.
5. Set service objectives and conduct failure, key-rotation, backup restore and disaster recovery drills before taking customer traffic.
