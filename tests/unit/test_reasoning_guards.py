import pytest

from flagship.agents.reasoning import Step, bound_arguments, grounded
from flagship.contracts import Balance, Evidence, Work


def balance(account: str, value: int) -> Evidence:
    return Evidence(
        tool="get_account_balance",
        data=Balance.model_validate(
            {
                "account": {"account_id": account, "kind": "checking", "currency": "USD"},
                "available_cents": value,
            }
        ),
    )


@pytest.mark.parametrize(
    "action",
    [
        {"action": "call"},
        {"action": "call", "tool": "get_account_balance", "refs": [0]},
        {"action": "finish"},
        {"action": "clarify", "refs": [1]},
        {"action": "unsupported", "arguments": {"customer_id": "another"}},
    ],
)
def test_incoherent_model_actions_are_rejected(action) -> None:
    with pytest.raises(ValueError):
        Step.model_validate(action)


def test_grounded_comparison_refuses_duplicates_and_handles_ties() -> None:
    first, second = balance("AC-1001", 10), balance("AC-1002", 10)
    step = Step(action="finish", operation="highest_balance", refs=[0, 1])
    work = Work(skill="balance")
    with pytest.raises(ValueError, match="distinct"):
        grounded(work, step, [first, first])
    tie = grounded(work, step, [first, second])
    assert "tied" in tie.analysis.summary
    assert tie.analysis.executed_tools == ["get_account_balance", "get_account_balance"]


def test_spending_limit_and_explicit_reference_are_owned_by_server() -> None:
    step = Step(action="call", tool="get_recent_transactions", arguments={"limit": 1})
    args = bound_arguments(step, Work(skill="spending", account_id="AC-1001"))
    assert args == {"limit": 20, "account_id": "AC-1001"}
