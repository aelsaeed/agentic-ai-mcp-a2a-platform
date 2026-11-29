import secrets
import sqlite3
import time

import pytest
from a2a.server.context import ServerCallContext
from a2a.server.routes.common import StarletteUser
from a2a.types import a2a_pb2 as a2a
from starlette.authentication import SimpleUser

from flagship.agents.tasks import BoundedTaskStore
from flagship.mcp_server.store import Store
from flagship.security import Claims, CustomerAuth, LinkAuth
from flagship.settings import DOMAINS


def test_secured_keys_are_required_distinct_and_link_scoped(monkeypatch) -> None:
    for domain in DOMAINS:
        for pair in (("gateway", domain), (domain, "mcp")):
            name = "FLAGSHIP_KEY_" + "_".join(pair).upper()
            monkeypatch.delenv(name, raising=False)
    with pytest.raises(ValueError, match="FLAGSHIP_KEY"):
        LinkAuth("gateway", demo=False)
    for domain in DOMAINS:
        for pair in (("gateway", domain), (domain, "mcp")):
            name = "FLAGSHIP_KEY_" + "_".join(pair).upper()
            monkeypatch.setenv(name, secrets.token_urlsafe(32))
    auth = LinkAuth("gateway", False)
    server = LinkAuth("accounts", False)
    deadline = int(time.time() * 1000) + 3000
    claims = Claims(
        subject="demo-alex", caller="gateway", audience="accounts", deadline_ms=deadline
    )
    valid = "Bearer " + auth.sign(claims)
    assert server.verify(valid, "accounts") == claims
    assert server.verify(valid, "payments") is None
    payload, signature = valid.split(".")
    assert (
        server.verify(
            payload + "." + ("X" if signature[0] != "X" else "Y") + signature[1:], "accounts"
        )
        is None
    )
    assert server.verify("Bearer invalid-base64.ignored", "accounts") is None
    for delta in (-9000, 90000):
        invalid = claims.model_copy(update={"deadline_ms": deadline + delta})
        assert server.verify("Bearer " + auth.sign(invalid), "accounts") is None

    key = secrets.token_urlsafe(32)
    monkeypatch.setenv("FLAGSHIP_KEY_GATEWAY_ACCOUNTS", key)
    monkeypatch.setenv("FLAGSHIP_KEY_ACCOUNTS_MCP", key)
    with pytest.raises(ValueError, match="distinct"):
        LinkAuth("accounts", False)


def test_customer_credentials_are_exact_and_configured(monkeypatch) -> None:
    first, second = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    monkeypatch.setenv("FLAGSHIP_CUSTOMER_TOKENS", "{}")
    with pytest.raises(ValueError):
        CustomerAuth(False)
    monkeypatch.setenv(
        "FLAGSHIP_CUSTOMER_TOKENS",
        f'{{"demo-alex":"{first}","demo-jamie":"{second}"}}',
    )
    auth = CustomerAuth(False)
    assert auth.authenticate(f"Bearer {first}") == "demo-alex"
    assert auth.authenticate(f"Bearer {second}") == "demo-jamie"
    assert auth.authenticate("Bearer demo-alex") is None
    assert auth.authenticate("Token example") is None


async def test_task_history_evicts_old_terminal_entries_without_removing_active_tasks() -> None:
    store = BoundedTaskStore(capacity=1)
    alex = ServerCallContext(user=StarletteUser(SimpleUser("demo-alex")))
    jamie = ServerCallContext(user=StarletteUser(SimpleUser("demo-jamie")))
    completed = a2a.TaskStatus(state=a2a.TaskState.TASK_STATE_COMPLETED)
    working = a2a.TaskStatus(state=a2a.TaskState.TASK_STATE_WORKING)
    for name, status in (("first", completed), ("active", working), ("latest", completed)):
        await store.save(a2a.Task(id=name, context_id="c", status=status), alex)
    assert await store.get("first", alex) is None
    assert await store.get("active", alex) is not None
    assert await store.get("latest", jamie) is None
    await store.delete("latest", alex)
    assert await store.get("latest", alex) is None


def test_seed_is_query_only_after_setup() -> None:
    store = Store()
    try:
        assert store.ready()
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            store.db.execute("DELETE FROM accounts")
    finally:
        store.db.close()
