# Harbor architecture

The gateway accepts a validated REST message and authenticated customer. It classifies positive intent, binds references and allocates a monotonic local duration. Domain-specific work is delegated over A2A. Agent Cards advertise version, skills and example text. The gateway pins the discovered endpoint to its configured origin.

```mermaid
sequenceDiagram
    participant User
    participant G as Gateway
    participant A as Accounts
    participant M as MCP
    participant S as SQLite
    participant L as Optional model
    User->>G: Ask which account holds the highest balance
    G->>L: Classify and identify exclusions
    G->>A: Signed A2A streamed work
    A-->>G: Submitted then working
    A->>M: Discover scoped tools
    A->>L: Request structured tool decision
    L-->>A: List owned accounts
    A->>M: Invoke list with bound identity
    M->>S: Read owned account IDs
    A->>L: Select account references
    L-->>A: Choose the balance tool and known IDs
    A->>M: Read balances under the same owner scope
    A->>L: Select evidence and comparison operation
    A->>A: Calculate and render verified facts
    A-->>G: Typed artifact and terminal update
    G-->>User: Evidence and trace ID
```

The semantic router and Accounts workflow share one validated model adapter. Independent workload tokens carry identity and deadline into MCP. The model sees only a task's instructions and authorized evidence, and chooses among closed action shapes. The agent enforces role scope, argument types, explicit references, evidence indices, one absolute deadline, and four tool calls with at most seven outer decision rounds. Account-list expansion includes one additional transition when the model selects the listed comparison operands. The service computes comparisons and renders the response using typed values.

Ordinary reads use validated argument binding after semantic or offline classification. Explicit balance comparisons can enter the bounded Accounts workflow. Clear references without an antecedent prompt for clarification because the REST interface is single-turn. Payments and Support delegate scoped read tools. No component exposes a financial write operation. Concurrent gateway branches keep successful results when another branch fails.

[Protocol interoperability](protocol-interoperability.md) · [Decision records](adr/README.md)
