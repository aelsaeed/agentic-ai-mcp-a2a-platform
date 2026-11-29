"""Plain-text interpretation and deterministic rendering for generic A2A clients."""

from flagship.catalog import CAPABILITIES
from flagship.contracts import (
    Accounts,
    Balance,
    Documents,
    Domain,
    Evidence,
    Payment,
    PaymentLimits,
    Skill,
    Spending,
    Transactions,
    Work,
)
from flagship.policies import Decision, bind, guard, offline_intents
from flagship.security import Subject

EXAMPLES: dict[Skill, str] = {
    "account_list": "Which accounts do I hold?",
    "balance": "Show the balance for AC-1001.",
    "transactions": "List recent transactions for AC-1001.",
    "spending": "Summarize my spending by category.",
    "payment_status": "What is the status of PM-1001?",
    "payment_limits": "How much can I send per payment?",
    "payment_policy": "Where can I read the payment dispute policy?",
    "product": "Describe Harbor Savings.",
    "support_policy": "How do I replace a lost debit card?",
    "help": "How can I reach the support desk?",
}


def text_work(
    text: str,
    subject: Subject,
    domain: Domain,
    pending: Skill | None,
) -> tuple[Work | None, Decision | None, Skill | None]:
    if decision := guard(text, subject):
        return None, decision, None
    matches = offline_intents(text)
    if any(CAPABILITIES[skill].domain != domain for skill in matches):
        return None, Decision("unsupported", f"This agent handles {domain} inquiries."), None
    skills = matches or ([pending] if pending else [])
    if len(skills) > 1:
        return None, Decision("clarification_required", "Ask for one item at a time."), None
    work, decision = bind(text, skills)
    return (work[0] if work else None, decision, skills[0] if len(skills) == 1 else None)


def money(cents: int) -> str:
    return f"{'-' if cents < 0 else ''}${abs(cents) // 100:,}.{abs(cents) % 100:02d}"


def render(evidence: Evidence) -> str:
    data = evidence.data
    match data:
        case Accounts(accounts=accounts):
            return ", ".join(f"{item.account_id} ({item.kind})" for item in accounts)
        case Balance(account=account, available_cents=cents):
            return f"{account.account_id} available balance is {money(cents)}."
        case Transactions(transactions=transactions):
            return (
                "; ".join(
                    f"{tx.date} {tx.merchant} {money(tx.amount_cents)}" for tx in transactions
                )
                or "No transactions in this range."
            )
        case Payment(payment_id=payment_id, status=status, amount_cents=cents):
            return f"Payment {payment_id} for {money(cents)} is {status}."
        case PaymentLimits(daily_cents=daily, per_payment_cents=per_payment):
            return f"Daily limit {money(daily)}. Per payment {money(per_payment)}."
        case Documents(documents=documents):
            return (
                " ".join(f"{doc.title}. {doc.text}" for doc in documents) or "No matching document."
            )
        case Spending(category_cents=categories):
            return (
                ", ".join(f"{category} {money(value)}" for category, value in categories.items())
                or "No debits in this range."
            )
