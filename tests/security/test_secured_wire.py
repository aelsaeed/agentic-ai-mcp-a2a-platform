"""Secured deployments use real TCP and one-use proofs for each RPC request."""

import json
import time

import httpx
import jwt
import pytest

from flagship.fixtures import PRIMARY_ALIAS, PRIMARY_CUSTOMER, SECONDARY_CUSTOMER
from flagship.security import Binding, Claims, LinkAuth, generate_credentials
from flagship.settings import Settings
from tests.contract.test_generic_client import message, rpc
from tests.wire import services


def send_body(method: str, **params: object) -> bytes:
    return json.dumps(rpc(method, **params), separators=(",", ":")).encode()


@pytest.fixture
def identity_directory(tmp_path):
    directory = tmp_path / "identity"
    generate_credentials(directory)
    return directory


async def test_secured_gateway_and_generic_client(identity_directory) -> None:
    settings = Settings(credentials_path=identity_directory)
    customer = json.loads((identity_directory / "client.json").read_text())[PRIMARY_ALIAS]
    ops = (identity_directory / "metrics.token").read_text().strip()
    signer = LinkAuth("gateway", False, identity_directory)
    assert not LinkAuth("mcp", False, identity_directory).signing

    async with services(settings) as live, httpx.AsyncClient(trust_env=False) as client:
        gateway = live.settings.urls["gateway"]
        accounts = live.settings.urls["accounts"] + "/a2a"
        report = await client.post(
            f"{gateway}/v1/ask",
            json={"prompt": "Show my balance"},
            headers={"authorization": f"Bearer {customer}"},
        )
        assert report.json()["results"][0]["evidence"]["data"]["available_cents"] == 125430
        denied = await client.post(
            f"{gateway}/v1/ask",
            json={"prompt": "Balance of AC-2002"},
            headers={"authorization": f"Bearer {customer}"},
        )
        assert denied.json()["results"][0]["error"] == "not_available"
        starter = await client.post(
            f"{gateway}/v1/ask",
            json={"prompt": "Show my balance"},
            headers={"authorization": f"Bearer {PRIMARY_ALIAS}"},
        )
        assert starter.status_code == 401
        assert (await client.get(f"{gateway}/v1/config")).status_code == 401
        assert (await client.get(f"{gateway}/metrics")).status_code == 401
        assert (
            await client.get(f"{gateway}/metrics", headers={"authorization": f"Bearer {ops}"})
        ).status_code == 200

        deadline = int(time.time() * 1000) + 5500
        claims = Claims(
            subject=PRIMARY_CUSTOMER, caller="gateway", audience="accounts", deadline_ms=deadline
        )
        body = send_body("SendMessage", message=message({"text": "What is my balance?"}))

        def proof(data: bytes, statement: Claims = claims) -> dict[str, str]:
            signed = signer.sign(statement, Binding.http("POST", "/a2a", data))
            return {
                "authorization": f"Bearer {signed}",
                "a2a-version": "1.0",
                "content-type": "application/json",
            }

        headers = proof(body)
        tampered = await client.post(accounts, content=body + b" ", headers=headers)
        assert tampered.status_code == 401
        result = await client.post(accounts, content=body, headers=headers)
        task = result.json()["result"]["task"]
        assert task["status"]["state"] == "TASK_STATE_COMPLETED"
        replay = await client.post(accounts, content=body, headers=headers)
        assert replay.status_code == 401

        foreign = claims.model_copy(update={"subject": SECONDARY_CUSTOMER})
        poll = send_body("GetTask", id=task["id"])
        owner = await client.post(accounts, content=poll, headers=proof(poll))
        stranger = await client.post(accounts, content=poll, headers=proof(poll, foreign))
        assert owner.json()["result"]["id"] == task["id"]
        assert "error" in stranger.json()

        wrong = claims.model_copy(update={"audience": "payments"})
        assert (
            await client.post(accounts, content=body, headers=proof(body, wrong))
        ).status_code == 401
        expired = claims.model_copy(update={"deadline_ms": deadline - 12000})
        assert (
            await client.post(accounts, content=body, headers=proof(body, expired))
        ).status_code == 401
        invalid = proof(body)
        token = invalid["authorization"].removeprefix("Bearer ")
        replacement = jwt.encode(
            jwt.decode(token, options={"verify_signature": False}), "x" * 32, algorithm="HS256"
        )
        invalid["authorization"] = f"Bearer {replacement}"
        assert (await client.post(accounts, content=body, headers=invalid)).status_code == 401
