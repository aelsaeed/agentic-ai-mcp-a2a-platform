import sqlite3
from pathlib import Path

import jwt
import pytest
from a2a.server.context import ServerCallContext
from a2a.server.routes.common import StarletteUser
from a2a.types import a2a_pb2 as a2a
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from starlette.authentication import SimpleUser

from flagship.agents.tasks import BoundedTaskStore
from flagship.fixtures import PRIMARY_CUSTOMER, SECONDARY_CUSTOMER
from flagship.mcp_server.store import Store
from flagship.security import JwtIdentity, LinkAuth, ReplayWindow, generate_credentials


def test_secured_settings_require_correct_role_file(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="requires"):
        LinkAuth("gateway", demo=False)
    root = tmp_path / "credentials"
    generate_credentials(root)
    with pytest.raises(ValueError, match="match the service"):
        LinkAuth("gateway", False, root / "accounts.json")
    with pytest.raises(FileExistsError):
        generate_credentials(root)


def test_customer_jwt_accepts_opaque_subject_only_for_issuer_audience() -> None:
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)
    verifier = JwtIdentity(public.decode(), "synthetic-idp", "harbor", "EdDSA")
    payload = {"iss": "synthetic-idp", "aud": "harbor", "sub": "customer_42", "exp": 2000000000}
    assert (
        verifier.authenticate("Bearer " + jwt.encode(payload, private, algorithm="EdDSA"))
        == "customer_42"
    )
    invalid = payload | {"aud": "elsewhere"}
    assert (
        verifier.authenticate("Bearer " + jwt.encode(invalid, private, algorithm="EdDSA")) is None
    )
    assert verifier.authenticate("Token test") is None


def test_replay_window_retains_only_unexpired_proofs() -> None:
    cache = ReplayWindow()
    assert cache.accept("proof", 105, 100)
    assert not cache.accept("proof", 105, 104)
    assert cache.accept("another", 108, 105)
    assert "proof" not in cache.seen


async def test_task_history_evicts_old_terminal_entries_without_removing_active_tasks() -> None:
    store = BoundedTaskStore(capacity=1)
    primary = ServerCallContext(user=StarletteUser(SimpleUser(PRIMARY_CUSTOMER)))
    secondary = ServerCallContext(user=StarletteUser(SimpleUser(SECONDARY_CUSTOMER)))
    completed = a2a.TaskStatus(state=a2a.TaskState.TASK_STATE_COMPLETED)
    working = a2a.TaskStatus(state=a2a.TaskState.TASK_STATE_WORKING)
    for name, status in (("first", completed), ("active", working), ("latest", completed)):
        await store.save(a2a.Task(id=name, context_id="c", status=status), primary)
    assert await store.get("first", primary) is None
    assert await store.get("active", primary) is not None
    assert await store.get("latest", secondary) is None
    await store.delete("latest", primary)
    assert await store.get("latest", primary) is None
    waiting = a2a.TaskStatus(state=a2a.TaskState.TASK_STATE_INPUT_REQUIRED)
    await store.save(a2a.Task(id="paused", context_id="c", status=waiting), primary)
    await store.save(a2a.Task(id="complete", context_id="c", status=completed), primary)
    assert await store.get("paused", primary) is None


def test_seed_is_query_only_after_setup() -> None:
    store = Store()
    try:
        assert store.ready()
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            store.db.execute("DELETE FROM accounts")
    finally:
        store.db.close()
