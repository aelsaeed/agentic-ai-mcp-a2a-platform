import time

import httpx
import httpx2

from flagship.contracts import Work
from flagship.fixtures import PRIMARY_CUSTOMER
from flagship.mcp_server.store import Store
from flagship.observability import Telemetry
from flagship.protocols.mcp import McpTools
from flagship.security import Claims, LinkAuth
from tests.e2e.test_gateway import ask
from tests.wire import services


async def test_each_domain_tool_returns_grounded_fixture_data() -> None:
    prompts = {
        "Show the accounts I own": ("account_list", "get_customer_accounts", "AC-1002"),
        "Give me expenses by category": ("spending", "get_recent_transactions", "7191"),
        "Read the statement for AC-1002": (
            "transactions",
            "get_recent_transactions",
            "Harbor Interest",
        ),
        "What are the payment limits?": ("payment_limits", "get_payment_limits", "80000"),
        "Help me with a payment dispute": (
            "payment_policy",
            "search_support_policies",
            "pol-dispute",
        ),
        "Describe Harbor Savings": ("product", "search_product_information", "prod-savings"),
        "Find me a human to help": ("help", "search_support_policies", "pol-help"),
    }
    async with (
        services() as stack,
        httpx.AsyncClient(
            base_url=stack.settings.urls["gateway"],
            trust_env=False,
        ) as http,
    ):
        for prompt, (skill, tool, fact) in prompts.items():
            answer = await ask(http, prompt)
            assert answer.status == "ok"
            item = answer.results[0]
            assert item.skill == skill and item.evidence.tool == tool
            assert fact in item.evidence.data.model_dump_json()


async def test_output_validation_fails_closed_over_wire(monkeypatch) -> None:
    monkeypatch.setattr(Store, "balance", lambda *args: {"unexpected": "payload-sentinel"})
    async with (
        services() as stack,
        httpx.AsyncClient(
            base_url=stack.settings.urls["gateway"],
            trust_env=False,
        ) as http,
    ):
        answer = await ask(http, "Show my balance")
        assert answer.results[0].error == "tool_unavailable"
        assert "payload-sentinel" not in answer.model_dump_json()


async def test_agent_mcp_client_rejects_wrong_domain_and_missing_payment_id() -> None:
    async with httpx2.AsyncClient(trust_env=False) as client:
        tools = McpTools(
            "http://127.0.0.1:1",
            "payments",
            LinkAuth("payments", True),
            client,
            Telemetry("test"),
        )
        claims = Claims(
            subject=PRIMARY_CUSTOMER,
            caller="gateway",
            audience="payments",
            deadline_ms=int(time.time() * 1000) + 1000,
        )
        for packet in (Work(skill="balance"), Work(skill="payment_status")):
            outcome = await tools.use(packet, claims)
            assert outcome.error == "invalid_arguments" and outcome.evidence is None
