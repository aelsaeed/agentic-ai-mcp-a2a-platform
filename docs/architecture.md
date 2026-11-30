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

Ordinary reads use validated argument binding after semantic or offline classification. Clear references without an antecedent prompt for clarification because the REST interface is single-turn. Payments and Support delegate scoped read tools. No component exposes a financial write operation. Concurrent gateway branches keep successful results when another branch fails.

## Planning, trusted execution and grounded rendering

Harbor separates three responsibilities. A model may hold the first. It never holds the other two.

| Stage | Owner | What it may decide | What it cannot decide |
| --- | --- | --- | --- |
| Semantic plan | Model router in model mode. Documented rules in offline mode | A closed `Plan`: disposition (route, clarify, unsupported), intents, declined intents, `comparison` (none, highest_balance, lowest_balance) and `reference` (self, other_person, explicit_record, general) | Identity, tool names, tool arguments, record IDs, budgets, rendered values |
| Trusted execution | Gateway and agents | Whether a plan may run. A private read with `reference: other_person` and no explicit ID returns clarification. A comparison runs only in the bounded Accounts workflow, or is declined offline. Argument binding, role tool allowlists, owner predicates, deadlines and retries | — |
| Grounded rendering | Agents | Text built only from typed MCP results. Comparisons are computed by code over cited balances | — |

In model mode the comparison workflow starts from the plan's `comparison` field, not from keywords. Inside the workflow, the model chooses closed actions: list accounts, select operands, cite evidence indices and finish. Trusted code requires the finishing operation to equal the planned one, at most four tool calls and seven decision rounds, and two distinct cited balances. A planned comparison that does not complete fails visibly. The gateway rejects any completed comparison whose analysis lacks the planned operation or does not cite its primary evidence. It is never answered with a single default balance. An explicit record ID in the text is a structural fact. It overrides the model's reference label and leaves ownership to the data layer.

Offline mode keeps a small, documented rule set for reproducibility. It detects comparisons only with an explicit balance intent and a short vocabulary, and declines them as `unsupported` because there is no model to run the workflow. Third-party detection uses structural rules: possessives, possessive pronouns and relation phrases. Generic A2A text clients use the same deterministic interpretation. In model mode, the Accounts agent asks the semantic planner whether a text balance request is a comparison.

[Protocol interoperability](protocol-interoperability.md) · [Decision records](adr/README.md)
