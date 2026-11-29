"""Domain capabilities and the allowlisted MCP tool for each skill."""

from dataclasses import dataclass

from flagship.contracts import Domain, Skill, Work


@dataclass(frozen=True)
class Capability:
    domain: Domain
    tool: str
    title: str


CAPABILITIES: dict[Skill, Capability] = {
    "account_list": Capability("accounts", "get_customer_accounts", "List customer accounts"),
    "balance": Capability("accounts", "get_account_balance", "Read an available balance"),
    "transactions": Capability("accounts", "get_recent_transactions", "Read recent transactions"),
    "spending": Capability("accounts", "get_recent_transactions", "Summarize recent spending"),
    "payment_status": Capability("payments", "get_payment_status", "Check an existing payment"),
    "payment_limits": Capability(
        "payments", "get_payment_limits", "Read applicable payment limits"
    ),
    "payment_policy": Capability("payments", "search_support_policies", "Read payment policies"),
    "product": Capability("support", "search_product_information", "Browse synthetic products"),
    "support_policy": Capability("support", "search_support_policies", "Read service policies"),
    "help": Capability("support", "search_support_policies", "Find help and escalation options"),
}


def tool_args(work: Work) -> dict[str, str | int | None]:
    if work.skill == "balance":
        return {"account_id": work.account_id}
    if work.skill in ("transactions", "spending"):
        return {"account_id": work.account_id, "limit": 5 if work.skill == "transactions" else 20}
    if work.skill == "payment_status":
        return {"payment_id": work.payment_id}
    if work.skill in ("payment_policy", "product", "support_policy", "help"):
        return {"topic": work.topic}
    return {}
