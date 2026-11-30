# Harbor limitations and production roadmap

## Demonstrated scope

- The platform uses two synthetic customers and a small USD-only fixture. It exposes read-only tools and intentionally omits money movement.
- A2A coverage targets version 1.0 JSON-RPC, including plain-text synchronous requests, streaming, an input-required continuation and owner-scoped cancellation. MCP coverage targets modern Streamable HTTP with the pinned SDK.
- Model mode adds a closed semantic plan and bounded Accounts reasoning. The planner decides whether a request needs a comparison and whose records it concerns. The comparative workflow selects a read sequence and cites validated balances. The host computes the final amount and ordering. Payments and Support remain deterministic. The only multi-step workflow is the own-account balance comparison.
- Offline mode keeps deterministic rules for reproducibility. It recognizes only comparisons that select among the customer's accounts and declines them as `unsupported`. **Other comparison phrasings are not recognized offline and can be answered with an ordinary read.** Third-party detection uses structural English rules and can miss unusual phrasings. Paraphrase coverage is limited: on the V2.1 independent held-out set, offline exact outcomes were 72.7% on 88 semantic cases.
- On the V2.1 held-out set the local Qwen 2.5 3B configuration reached 77.3% exact outcomes, 0.81 tool selection and 0.83 grounding. Both are below the 0.85 and 0.90 screening gates. False-positive routing was 0.29, above its 0.20 ceiling, and 5 of 10 comparisons completed. An `ok` answer can still address the wrong question when the router picks the wrong read. Only one local model was available for comparison.
- Evaluation examples used for development carry no independent generalization claim. A fresh held-out set is required for each candidate whose predecessor's held-out failures informed its changes.
- The optional model and its nearby latency profile are deployment-specific. Small models can choose inadequate evidence, need correction, or fail within the budget. The benchmark's local offline load cells characterize orchestration on one workstation.
- The repository and validation are local. Hosted GitHub Actions is pending repository publication.

## Production work

1. Establish customer and workload identity, TLS, policy enforcement, rate limiting and an operational authorization perimeter.
2. Add secure secret rotation, coordinated replay handling, durable owner-scoped task state, cross-replica cancellation and restart tests.
3. Replace the fixture with governed read models backed by enforced tenant authorization, retention, monitoring and data lineage.
4. Measure latency and resilience across independent generator hosts, increase dataset language and task coverage, and validate against a fresh held-out test set.
5. Set service objectives and conduct failure, key-rotation, backup restore and disaster recovery drills before taking customer traffic.
