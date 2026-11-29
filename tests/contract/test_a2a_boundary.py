import json
import time

import httpx
import pytest
from a2a.types import a2a_pb2 as a2a
from google.protobuf.json_format import MessageToDict, ParseDict
from google.protobuf.struct_pb2 import Value

from flagship.agents.app import make_card
from flagship.contracts import Outcome, Work
from flagship.fixtures import PRIMARY_CUSTOMER
from flagship.observability import Telemetry
from flagship.protocols.a2a import A2AAgents, validate_outcome
from flagship.security import LinkAuth
from flagship.settings import Settings


def expiry() -> int:
    return int(time.time() * 1000) + 1500


async def test_rogue_card_cannot_redirect_a_signed_delegation() -> None:
    settings = Settings()
    card = make_card("accounts", "http://another-agent.invalid")

    def respond(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/.well-known/agent-card.json"
        assert "authorization" not in request.headers
        return httpx.Response(200, json=MessageToDict(card))

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
        gateway = A2AAgents(settings, LinkAuth("gateway", True), http, Telemetry("gateway"))
        result = await gateway.exchange(
            Work(skill="balance"), "accounts", PRIMARY_CUSTOMER, expiry(), 1
        )
        assert result.error == "invalid_agent_response" and result.evidence is None


async def test_mismatched_streamed_artifact_triggers_cancel_and_never_reaches_user() -> None:
    settings = Settings()
    card = make_card("accounts", settings.urls["accounts"])
    task_id = "synthetic-task"
    method_calls = []

    def make_event(result: a2a.StreamResponse) -> str:
        return (
            "data: "
            + json.dumps({"jsonrpc": "2.0", "id": "id", "result": MessageToDict(result)})
            + "\n\n"
        )

    def respond(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return httpx.Response(200, json=MessageToDict(card))
        message = json.loads(request.content)
        method_calls.append(message["method"])
        assert request.headers["authorization"].startswith("Bearer ")
        if message["method"] == "CancelTask":
            assert message["params"]["id"] == task_id
            return httpx.Response(
                200,
                json={
                    "jsonrpc": "2.0",
                    "id": message["id"],
                    "result": {
                        "id": task_id,
                        "contextId": "ctx",
                        "status": {"state": "TASK_STATE_CANCELED"},
                    },
                },
            )
        task = a2a.Task(
            id=task_id,
            context_id="ctx",
            status=a2a.TaskStatus(
                state=a2a.TaskState.TASK_STATE_WORKING,
            ),
        )
        bad_part = a2a.Part(data=ParseDict({"extra": "payload-sentinel"}, Value()))
        event = a2a.TaskArtifactUpdateEvent(
            task_id="unrelated-task",
            context_id="ctx",
            artifact=a2a.Artifact(artifact_id="artifact", parts=[bad_part]),
            last_chunk=True,
        )
        body = make_event(a2a.StreamResponse(task=task)) + make_event(
            a2a.StreamResponse(artifact_update=event)
        )
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, text=body)

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
        gateway = A2AAgents(settings, LinkAuth("gateway", True), http, Telemetry("gateway"))
        reply = await gateway.exchange(
            Work(skill="balance"), "accounts", PRIMARY_CUSTOMER, expiry(), 1
        )
    assert method_calls == ["SendStreamingMessage", "CancelTask"]
    assert (
        reply.error == "invalid_agent_response"
        and "payload-sentinel" not in reply.model_dump_json()
    )


def test_completed_a2a_task_cannot_carry_failed_or_mismatched_outcome() -> None:
    work = Work(skill="balance")
    state = a2a.TaskState.TASK_STATE_COMPLETED
    cases = [
        Outcome(skill="transactions", agent="accounts", error="invalid_arguments"),
        Outcome(skill="balance", agent="accounts"),
        Outcome(skill="balance", agent="accounts", error="not_available"),
    ]
    for result in cases:
        with pytest.raises(ValueError):
            validate_outcome(result, work, "accounts", state)
