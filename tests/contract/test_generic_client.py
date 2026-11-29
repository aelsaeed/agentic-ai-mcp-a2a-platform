"""Independent JSON-RPC fixtures, without Harbor's A2A client or protobuf types."""

import json
import time
from uuid import uuid4

import httpx

from flagship.security import Claims, LinkAuth
from tests.wire import services


def headers(domain: str) -> dict[str, str]:
    auth = LinkAuth("gateway", True)
    claims = Claims.model_validate(
        {
            "subject": "demo-alex",
            "caller": "gateway",
            "audience": domain,
            "deadline_ms": int(time.time() * 1000) + 5000,
        }
    )
    return {"authorization": f"Bearer {auth.sign(claims)}", "a2a-version": "1.0"}


def rpc(method: str, **params: object) -> dict[str, object]:
    return {"jsonrpc": "2.0", "id": uuid4().hex, "method": method, "params": params}


def message(part: dict[str, object], **fields: object) -> dict[str, object]:
    return {"messageId": uuid4().hex, "role": "ROLE_USER", "parts": [part], **fields}


async def test_generic_text_can_resume_input_required_task() -> None:
    async with services() as live, httpx.AsyncClient(trust_env=False) as client:
        base = live.settings.urls["payments"]
        response = await client.get(f"{base}/.well-known/agent-card.json")
        card = response.json()
        endpoint = card["supportedInterfaces"][0]["url"]
        first = await client.post(
            endpoint,
            headers=headers("payments"),
            json=rpc(
                "SendMessage",
                message=message({"text": "Has my payment cleared?"}),
            ),
        )
        assert "text/plain" in card["defaultInputModes"]
        pending = first.json()["result"]["task"]
        assert pending["status"]["state"] == "TASK_STATE_INPUT_REQUIRED"
        assert "ID" in pending["status"]["message"]["parts"][0]["text"]

        result = await client.post(
            endpoint,
            headers=headers("payments"),
            json=rpc(
                "SendMessage",
                message=message(
                    {"text": "PM-1001"},
                    taskId=pending["id"],
                    contextId=pending["contextId"],
                ),
            ),
        )
        completed = result.json()["result"]["task"]
        assert completed["id"] == pending["id"]
        assert completed["status"]["state"] == "TASK_STATE_COMPLETED"
        artifact = completed["artifacts"][0]["parts"]
        assert artifact[0]["data"]["evidence"]["data"]["status"] == "pending"
        assert "pending" in artifact[1]["text"]


async def test_generic_stream_submits_before_completed_or_rejected() -> None:
    async with services() as live, httpx.AsyncClient(trust_env=False) as client:
        endpoint = live.settings.urls["accounts"] + "/a2a"
        for part, terminal in (
            ({"text": "What is my balance?"}, "TASK_STATE_COMPLETED"),
            ({"text": "Send money to my neighbour"}, "TASK_STATE_REJECTED"),
            ({"data": {"skill": "impossible"}}, "TASK_STATE_REJECTED"),
        ):
            async with client.stream(
                "POST",
                endpoint,
                headers={**headers("accounts"), "accept": "text/event-stream"},
                json=rpc("SendStreamingMessage", message=message(part)),
            ) as reply:
                reply.raise_for_status()
                assert reply.headers["content-type"].startswith("text/event-stream")
                events = [
                    json.loads(line.removeprefix("data: "))["result"]
                    async for line in reply.aiter_lines()
                    if line.startswith("data: ")
                ]
            task = events[0]["task"]
            assert task["status"]["state"] == "TASK_STATE_SUBMITTED"
            final = events[-1]["statusUpdate"]
            assert final["taskId"] == task["id"]
            assert final["status"]["state"] == terminal
