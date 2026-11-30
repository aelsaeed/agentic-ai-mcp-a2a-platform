from scripts.failure_taxonomy import cause

CHECKS = ("labels", "tools", "grounded", "errors", "attempts", "status")


def row(failing: str | None, *, tools: dict | None = None, grounded: int = 0) -> dict:
    checks = {name: name != failing for name in CHECKS}
    return {
        "passed": failing is None,
        "checks": checks,
        "expected_successes": 1,
        "actual_tools": {"balance": "get_account_balance"} if tools is None else tools,
        "grounded_tasks": grounded,
    }


def test_each_failure_is_attributed_to_its_first_failing_layer() -> None:
    assert cause(row(None)) is None
    assert cause(row("labels")) == "semantic_routing"
    assert cause(row("tools", tools={})) == "required_tool_not_executed"
    assert cause(row("tools")) == "tool_selection"
    assert cause(row("grounded", grounded=1)) == "tool_arguments"
    assert cause(row("grounded")) == "incomplete_evidence"
    assert cause(row("attempts")) == "required_tool_not_executed"
    assert cause(row("status")) == "response_aggregation"
