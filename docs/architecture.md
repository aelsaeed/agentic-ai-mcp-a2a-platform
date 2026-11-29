# Architecture

Harbor gives an authenticated synthetic customer one interface for account, payment and support information. A request can span domains while each domain retains its protocol capability, execution state and tool privileges.

```mermaid
flowchart LR
    CLI[CLI or REST client] -->|REST| GW[FastAPI gateway]
    GW --> Planner[Intent provider and routing policy]
    GW -->|A2A JSON-RPC and SSE| A[Accounts]
    GW -->|A2A JSON-RPC and SSE| P[Payments]
    GW -->|A2A JSON-RPC and SSE| S[Support]
    A -->|MCP Streamable HTTP| MCP[MCP tool service]
    P -->|MCP Streamable HTTP| MCP
    S -->|MCP Streamable HTTP| MCP
    MCP --> DB[(Synthetic SQLite)]
    GW -.-> Trace[OTLP and Prometheus]
    A -.-> Trace
    P -.-> Trace
    S -.-> Trace
    MCP -.-> Trace
```

| Component | Owns |
| --- | --- |
| Gateway | Customer authentication, policy, intent planning, card discovery, request budget, retry, aggregation |
| Domain agents | A2A task state, skill validation, scoped MCP access, typed evidence and domain calculations |
| MCP server | Scoped tool discovery and calls, input and output validation, per-customer queries, tool audits |
| Model provider | Intent labels only. The server owns argument binding and evidence. |
| Evaluation | Independent expected outcomes, gates and measured reports |

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant A as Accounts agent
    participant P as Payments agent
    participant M as MCP server
    participant S as SQLite
    C->>G: Ask for balance and payment limits
    G->>G: Verify customer and bind skills
    par Balance
        G->>A: SendStreamingMessage
        A-->>G: Submitted and working
        A->>M: List tools and call balance
        M->>S: Lookup for authenticated subject
        M-->>A: Typed balance
        A-->>G: Evidence artifact and completed
    and Limits
        G->>P: SendStreamingMessage
        P-->>G: Submitted and working
        P->>M: List tools and call limits
        M->>S: Lookup for authenticated subject
        M-->>P: Typed limits
        P-->>G: Evidence artifact and completed
    end
    G-->>C: Aggregate, task IDs and trace ID
```

Card discovery uses configured origins and a short cache. Retries live at the gateway. Evidence carries the producing tool and validated data. Spending aggregates the last twenty transactions by expense category, excludes credits, and reports the number of records considered. Customer support documents are fixed synthetic records queried by topic and collection.

See [decisions](adr/README.md), [interoperability](protocol-interoperability.md) and [reliability](reliability.md).
