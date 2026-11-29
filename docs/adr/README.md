# Architecture decisions

Each row records an accepted decision for the reference deployment, a considered alternative and the trade-off it creates.

| ADR | Decision | Alternatives and consequences |
| --- | --- | --- |
| 001. Protocol roles | Use A2A for delegating and canceling agent tasks. Use MCP for discovering and invoking data tools. | A single internal RPC would simplify operations. The separate protocols preserve agent and tool interoperability and add two contract surfaces to maintain. |
| 002. Central coordination | Put intent planning, budgets, retry and aggregation in the gateway. | Peer delegation enables dynamic networks but makes duplicate work, audit and budgets harder to reason about in this workflow. Gateway capacity and reliability matter to every request. |
| 003. Orchestration framework | Use typed Python tasks, a semaphore and one fan-out/fan-in cycle. | LangGraph offers durable checkpoints and more expressive graph state. The read-only workflow has a single execution pass, so a graph dependency brings additional runtime and state complexity. |
| 004. Model provider | Give the model a classification port returning a closed set of labels. | Freeform planning or answer generation expands capability and widens the executable surface. Grounded typed rendering gives a narrower product and repeatable evidence. |
| 005. Time and retry | Propagate a signed deadline. Own retries at the gateway and reserve bounded cleanup time. | Independent retries at every hop can amplify load. Accepted tasks need explicit cancel or deadline cleanup. Short deadlines can yield partial answers by design. |
| 006. Identity | Carry verified customer identity on distinct audience-bound service links. Enforce tool and row scopes on the server. | A shared service key and body-provided tenant would be simpler and create broader privilege. Symmetric credentials ease local reproduction and require a stronger production replacement. |
| 007. Release gates | Require the checked-in expected outcomes and core line/branch thresholds in CI. | A judge-only gate is harder to reproduce. Explicit fixture facts and deterministic metrics give auditable releases while leaving semantic quality outside this corpus to further evaluation. |
| 008. Offline mode | Use deterministic rules and a synthetic SQLite fixture through the same wire interfaces. | Stubbing the protocols would shorten tests. The wire path verifies discovery, serialization, auth, task lifecycle and timeouts at local runtime cost. |
| 009. Deployment | Ship independent services in one small image. Keep A2A state in a bounded local store. | One process simplifies development, and Compose isolates service processes for integration. Shared event and task storage are needed before horizontal scaling. |
| 010. Observability | Propagate W3C trace headers and correlation IDs. Export controlled spans via OTLP and metrics via Prometheus. | SDK instrumentation alone provides less control over attributes and parentage. Explicit instrumentation gives a bounded audit vocabulary and requires maintenance when boundaries change. |
