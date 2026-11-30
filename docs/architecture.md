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

In model mode the comparison workflow starts from the plan's `comparison` field, not from keywords. Inside the workflow, the model chooses closed actions: list accounts, select operands, cite evidence indices and finish. Trusted code requires the finishing operation to equal the planned one, at most four tool calls and seven decision rounds, and two distinct cited balances. A planned comparison that does not complete fails visibly. The gateway rejects any completed comparison whose analysis lacks the planned operation or does not cite its primary evidence. It is never answered with a single default balance, including when the request also names an unrelated record ID. A comparison may refine a balance or an account-list read that the router chose. It never adds a read the router did not choose.

Third-party handling is per read. After binding, trusted code checks whether the request concerns someone else's records. That signal comes from the model's `reference` label or from the structural rules. If any private read is not bound to an explicit account or payment ID, the request returns clarification before any tool call. A read bound to an explicit ID proceeds, and MCP's owner check scopes it to the customer. An ID elsewhere in the request, including in a declined clause, does not exempt another read.

Offline mode keeps a small, documented rule set for reproducibility.
- **Comparisons.** It recognizes a comparison structurally, as a selection among the customer's own accounts ("which of my accounts", "my two accounts", "compare my balances") plus a superlative or a money comparative. It declines a recognized comparison as `unsupported`, because there is no model to run the workflow. Ordinary phrases such as "the most I can send" or "the most recent purchases" are not comparisons. Comparisons phrased without an account selection are not recognized offline and can be answered as an ordinary read.
- **Third parties.** Detection is structural: possessives, possessive pronouns, relation phrases, and a relative described as acting or holding ("what my brother spent"). A transfer word directly before the relation ("paid my sister") marks a payee, not an owner.
- **Generic A2A text clients.** They use the same interpretation and the same per-read third-party rule. In model mode, the Accounts agent makes one narrow semantic call for unbound private text reads to judge reference and comparison.

[Protocol interoperability](protocol-interoperability.md) · [Decision records](adr/README.md)
