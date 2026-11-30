"""Public REST, A2A artifact, and MCP result contracts."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

MAX_DEADLINE_MS = 30000
Domain = Literal["accounts", "payments", "support"]
Skill = Literal[
    "account_list",
    "balance",
    "transactions",
    "spending",
    "payment_status",
    "payment_limits",
    "payment_policy",
    "product",
    "support_policy",
    "help",
]
ErrorCode = Literal[
    "not_available",
    "invalid_arguments",
    "tool_unavailable",
    "agent_unavailable",
    "deadline_exceeded",
    "model_error",
    "invalid_agent_response",
    "overloaded",
    "canceled",
    "clarification_required",
    "unsupported",
]
AccountId = Annotated[str, StringConstraints(pattern=r"^AC-[0-9]{4}$")]
PaymentId = Annotated[str, StringConstraints(pattern=r"^PM-[0-9]{4}$")]
Topic = Annotated[str, StringConstraints(min_length=1, max_length=120)]
Limit = Annotated[int, Field(ge=1, le=20, strict=True)]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Ask(Contract):
    prompt: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
    timeout_ms: Annotated[int, Field(ge=150, le=MAX_DEADLINE_MS, strict=True)] | None = None


Operation = Literal["report", "highest_balance", "lowest_balance"]
Comparison = Literal["none", "highest_balance", "lowest_balance"]


class Work(Contract):
    skill: Skill
    account_id: AccountId | None = None
    payment_id: PaymentId | None = None
    topic: Topic = "general"
    query: Annotated[str, StringConstraints(min_length=1, max_length=1000)] | None = None
    # Set by the planner. A non-report operation must return an analysis with that operation.
    operation: Operation = "report"


class Account(Contract):
    account_id: AccountId
    kind: Literal["checking", "savings"]
    currency: Literal["USD"]


class Accounts(Contract):
    accounts: list[Account]


class Balance(Contract):
    account: Account
    available_cents: int


class Transaction(Contract):
    date: str
    merchant: str
    category: str
    amount_cents: int


class Transactions(Contract):
    account: Account
    transactions: list[Transaction]


class Payment(Contract):
    payment_id: PaymentId
    status: Literal["completed", "pending", "failed"]
    amount_cents: int
    currency: Literal["USD"]


class PaymentLimits(Contract):
    daily_cents: int
    per_payment_cents: int
    currency: Literal["USD"]


class Document(Contract):
    document_id: str
    title: str
    text: str


class Documents(Contract):
    documents: list[Document]


ToolErrorCode = Literal[
    "not_available", "invalid_arguments", "tool_unavailable", "deadline_exceeded"
]


class ToolFailure(Contract):
    error: ToolErrorCode


class Spending(Contract):
    account: Account
    category_cents: dict[str, int]
    transactions_considered: Annotated[int, Field(ge=0, le=20)]


class Evidence(Contract):
    tool: str
    data: Accounts | Balance | Transactions | Payment | PaymentLimits | Documents | Spending


class AgentAnswer(Contract):
    summary: str
    operation: Operation
    evidence: Annotated[list[Evidence], Field(min_length=1, max_length=4)]
    executed_tools: Annotated[list[str], Field(min_length=1, max_length=4)]


class Outcome(Contract):
    skill: Skill
    agent: Domain
    evidence: Evidence | None = None
    error: ErrorCode | None = None
    task_id: str | None = None
    analysis: AgentAnswer | None = None
    attempts: Annotated[int, Field(ge=0, le=8)] = 1


class Answer(Contract):
    status: Literal[
        "ok",
        "partial",
        "failed",
        "unsupported",
        "clarification_required",
        "denied",
    ]
    correlation_id: str
    trace_id: str
    message: str
    error: ErrorCode | None = None
    requested_skills: list[Skill] = Field(default_factory=list)
    results: list[Outcome] = Field(default_factory=list)
