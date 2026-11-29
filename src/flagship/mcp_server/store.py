"""An in-memory SQLite database with an immutable, fictional fixture."""

import sqlite3
from threading import Lock
from typing import cast

from flagship.contracts import (
    Account,
    Accounts,
    Balance,
    Document,
    Documents,
    Payment,
    PaymentLimits,
    ToolFailure,
    Transactions,
)
from flagship.fixtures import PRIMARY_CUSTOMER, SECONDARY_CUSTOMER
from flagship.security import Subject

MISSING = ToolFailure(error="not_available")

DOCUMENTS = (
    (
        "prod-checking",
        "Harbor Checking",
        "A zero-monthly-fee synthetic checking account.",
        "product",
        "checking",
    ),
    (
        "prod-savings",
        "Harbor Savings",
        "A synthetic savings account with a savings-goal tracker.",
        "product",
        "savings",
    ),
    (
        "prod-card",
        "Harbor Debit Card",
        "A synthetic debit card available with Harbor Checking.",
        "product",
        "card",
    ),
    (
        "pol-access",
        "Access recovery",
        "Use the fictional support desk for sign-in recovery.",
        "support",
        "access",
    ),
    (
        "pol-card",
        "Card replacement",
        "Request a replacement from the fictional support desk.",
        "support",
        "card",
    ),
    (
        "pol-help",
        "Support and escalation",
        "Use the fictional support desk for manual review.",
        "support",
        "general",
    ),
    (
        "pol-dispute",
        "Payment disputes",
        "Open a dispute with the fictional support desk.",
        "payments",
        "dispute",
    ),
    (
        "pol-timing",
        "Payment timing",
        "Synthetic pending payments may take two business days.",
        "payments",
        "timing",
    ),
    (
        "pol-cancel",
        "Payment cancellation",
        "Ask the fictional support desk about pending payments.",
        "payments",
        "cancel",
    ),
)

SEED = f"""
CREATE TABLE accounts (
    subject TEXT NOT NULL, account_id TEXT NOT NULL, kind TEXT NOT NULL,
    available_cents INTEGER NOT NULL, PRIMARY KEY (subject, account_id)
);
CREATE TABLE transactions (
    subject TEXT NOT NULL, account_id TEXT NOT NULL, date TEXT NOT NULL,
    merchant TEXT NOT NULL, category TEXT NOT NULL, amount_cents INTEGER NOT NULL,
    FOREIGN KEY (subject, account_id) REFERENCES accounts(subject, account_id)
);
CREATE INDEX transaction_owner ON transactions(subject, account_id, date DESC);
CREATE TABLE payments (
    subject TEXT NOT NULL, payment_id TEXT NOT NULL, status TEXT NOT NULL,
    amount_cents INTEGER NOT NULL, PRIMARY KEY (subject, payment_id)
);
CREATE TABLE limits (
    subject TEXT PRIMARY KEY, daily_cents INTEGER NOT NULL, per_payment_cents INTEGER NOT NULL
);
CREATE TABLE documents (
    document_id TEXT PRIMARY KEY, title TEXT NOT NULL, text TEXT NOT NULL,
    collection TEXT NOT NULL, topic TEXT NOT NULL
);
INSERT INTO accounts VALUES
  ('{PRIMARY_CUSTOMER}', 'AC-1001', 'checking', 125430),
  ('{PRIMARY_CUSTOMER}', 'AC-1002', 'savings', 840000),
  ('{SECONDARY_CUSTOMER}', 'AC-2001', 'checking', 70215),
  ('{SECONDARY_CUSTOMER}', 'AC-2002', 'savings', 420000);
INSERT INTO transactions VALUES
  ('{PRIMARY_CUSTOMER}', 'AC-1001', '2026-11-20', 'Quay Grocer', 'groceries', -4321),
  ('{PRIMARY_CUSTOMER}', 'AC-1001', '2026-11-18', 'Tern Transit', 'transport', -250),
  ('{PRIMARY_CUSTOMER}', 'AC-1001', '2026-11-17', 'Quay Grocer', 'groceries', -2870),
  ('{PRIMARY_CUSTOMER}', 'AC-1001', '2026-11-15', 'Harbor Payroll', 'income', 250000),
  ('{PRIMARY_CUSTOMER}', 'AC-1002', '2026-11-01', 'Harbor Interest', 'income', 1500),
  ('{SECONDARY_CUSTOMER}', 'AC-2001', '2026-11-21', 'Island Cafe', 'dining', -2290),
  ('{SECONDARY_CUSTOMER}', 'AC-2001', '2026-11-18', 'Tern Transit', 'transport', -250),
  ('{SECONDARY_CUSTOMER}', 'AC-2002', '2026-11-02', 'Harbor Interest', 'income', 700);
INSERT INTO payments VALUES
  ('{PRIMARY_CUSTOMER}', 'PM-1001', 'pending', 2500),
  ('{PRIMARY_CUSTOMER}', 'PM-1002', 'completed', 18000),
  ('{SECONDARY_CUSTOMER}', 'PM-2001', 'failed', 700),
  ('{SECONDARY_CUSTOMER}', 'PM-2002', 'completed', 15000);
INSERT INTO limits VALUES
  ('{PRIMARY_CUSTOMER}', 200000, 80000), ('{SECONDARY_CUSTOMER}', 150000, 50000);
"""


class Store:
    def __init__(self) -> None:
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db_lock = Lock()
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.executescript(SEED)
        self.db.executemany("INSERT INTO documents VALUES (?, ?, ?, ?, ?)", DOCUMENTS)
        self.db.commit()
        self.db.execute("PRAGMA query_only = ON")

    def select(self, sql: str, *params: str | int) -> list[sqlite3.Row]:
        # Serialize both execution and consumption of the shared prepared-statement cache.
        with self.db_lock:
            return self.db.execute(sql, params).fetchall()

    @staticmethod
    def account(row: sqlite3.Row) -> Account:
        return Account(account_id=row["account_id"], kind=row["kind"], currency="USD")

    def accounts(self, subject: Subject) -> Accounts:
        rows = self.select(
            "SELECT account_id, kind FROM accounts WHERE subject = ? ORDER BY account_id",
            subject,
        )
        return Accounts(accounts=[self.account(row) for row in rows])

    def balance(self, subject: Subject, account_id: str | None) -> Balance | ToolFailure:
        rows = (
            self.select(
                """SELECT account_id, kind, available_cents FROM accounts
               WHERE subject = ? AND account_id = ?""",
                subject,
                account_id,
            )
            if account_id
            else self.select(
                """SELECT account_id, kind, available_cents FROM accounts
               WHERE subject = ? AND kind = 'checking' ORDER BY account_id LIMIT 1""",
                subject,
            )
        )
        if not rows:
            return MISSING
        return Balance(account=self.account(rows[0]), available_cents=rows[0]["available_cents"])

    def transactions(
        self,
        subject: Subject,
        account_id: str | None,
        limit: int,
    ) -> Transactions | ToolFailure:
        balance = self.balance(subject, account_id)
        if isinstance(balance, ToolFailure):
            return balance
        rows = self.select(
            """SELECT date, merchant, category, amount_cents FROM transactions
               WHERE subject = ? AND account_id = ? ORDER BY date DESC, merchant LIMIT ?""",
            subject,
            balance.account.account_id,
            limit,
        )
        return Transactions.model_validate(
            {
                "account": balance.account,
                "transactions": [dict(row) for row in rows],
            }
        )

    def payment(self, subject: Subject, payment_id: str) -> Payment | ToolFailure:
        rows = self.select(
            "SELECT payment_id, status, amount_cents FROM payments "
            "WHERE subject = ? AND payment_id = ?",
            subject,
            payment_id,
        )
        if not rows:
            return MISSING
        return Payment.model_validate({**dict(rows[0]), "currency": "USD"})

    def limits(self, subject: Subject) -> PaymentLimits | ToolFailure:
        rows = self.select("SELECT * FROM limits WHERE subject = ?", subject)
        if not rows:
            return MISSING
        row = rows[0]
        return PaymentLimits(
            currency="USD",
            daily_cents=row["daily_cents"],
            per_payment_cents=row["per_payment_cents"],
        )

    def documents(self, collection: str, topic: str) -> Documents:
        rows = self.select(
            """SELECT document_id, title, text FROM documents WHERE collection = ?
               AND (topic = ? OR ? = 'general') ORDER BY document_id""",
            collection,
            topic,
            topic,
        )
        return Documents(documents=[Document.model_validate(dict(row)) for row in rows])

    def ready(self) -> bool:
        return cast(int, self.select("SELECT COUNT(*) FROM accounts")[0][0]) == 4
