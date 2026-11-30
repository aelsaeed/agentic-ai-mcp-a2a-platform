"""Plain-text interpretation and rendering used by generic A2A clients."""

import pytest

from flagship.agents.text import money, render, text_work
from flagship.contracts import (
    Account,
    Accounts,
    Document,
    Documents,
    Evidence,
    Payment,
    PaymentLimits,
    Spending,
    Transaction,
    Transactions,
)

CHECKING = Account(account_id="AC-1001", kind="checking", currency="USD")


def test_text_work_scopes_requests_to_one_domain_and_one_skill() -> None:
    work, decision, _ = text_work("What is the status of PM-1001?", "accounts", None)
    assert work is None and decision.status == "unsupported"
    work, decision, _ = text_work("Show my balance and my recent transactions", "accounts", None)
    assert work is None and decision.status == "clarification_required"
    work, decision, pending = text_work("Has my payment cleared?", "payments", None)
    assert work is None and decision.status == "clarification_required"
    assert pending == "payment_status"
    work, decision, _ = text_work("PM-1002", "payments", "payment_status")
    assert decision is None and work.skill == "payment_status" and work.payment_id == "PM-1002"
    work, decision, _ = text_work("Please raise the cap on my transfers", "payments", None)
    assert work is None and decision.status == "unsupported"


@pytest.mark.parametrize(
    "evidence,expected",
    [
        (
            Evidence(tool="get_customer_accounts", data=Accounts(accounts=[CHECKING])),
            "AC-1001 (checking)",
        ),
        (
            Evidence(
                tool="get_recent_transactions",
                data=Transactions(
                    account=CHECKING,
                    transactions=[
                        Transaction(
                            date="2026-11-20",
                            merchant="Quay Grocer",
                            category="groceries",
                            amount_cents=-4321,
                        )
                    ],
                ),
            ),
            "2026-11-20 Quay Grocer -$43.21",
        ),
        (
            Evidence(
                tool="get_recent_transactions",
                data=Transactions(account=CHECKING, transactions=[]),
            ),
            "No transactions in this range.",
        ),
        (
            Evidence(
                tool="get_payment_status",
                data=Payment(
                    payment_id="PM-1001", status="pending", amount_cents=2500, currency="USD"
                ),
            ),
            "Payment PM-1001 for $25.00 is pending.",
        ),
        (
            Evidence(
                tool="get_payment_limits",
                data=PaymentLimits(daily_cents=200000, per_payment_cents=80000, currency="USD"),
            ),
            "Daily limit $2,000.00. Per payment $800.00.",
        ),
        (
            Evidence(
                tool="search_support_policies",
                data=Documents(
                    documents=[Document(document_id="pol-card", title="Card", text="Call us.")]
                ),
            ),
            "Card. Call us.",
        ),
        (
            Evidence(tool="search_support_policies", data=Documents(documents=[])),
            "No matching document.",
        ),
        (
            Evidence(
                tool="get_recent_transactions",
                data=Spending(
                    account=CHECKING,
                    category_cents={"groceries": 7191},
                    transactions_considered=3,
                ),
            ),
            "groceries $71.91",
        ),
        (
            Evidence(
                tool="get_recent_transactions",
                data=Spending(account=CHECKING, category_cents={}, transactions_considered=0),
            ),
            "No debits in this range.",
        ),
    ],
)
def test_render_states_only_typed_evidence(evidence: Evidence, expected: str) -> None:
    assert render(evidence) == expected


def test_money_formats_signed_cents() -> None:
    assert money(0) == "$0.00" and money(-5) == "-$0.05" and money(123456) == "$1,234.56"
