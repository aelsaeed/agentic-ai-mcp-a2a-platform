"""Official A2A card discovery and streamed JSON-RPC task exchange."""

import asyncio
import time
from collections.abc import Callable
from contextlib import aclosing
from uuid import uuid4

import httpx
from a2a.client import A2ACardResolver, ClientCallContext
from a2a.client.errors import A2AClientError, A2AClientTimeoutError, AgentCardResolutionError
from a2a.client.transports.jsonrpc import JsonRpcTransport
from a2a.types import a2a_pb2 as a2a
from a2a.utils.errors import A2AError
from google.protobuf.json_format import MessageToDict, ParseDict
from google.protobuf.struct_pb2 import Value
from pydantic import ValidationError

from flagship.agents.app import MODE, RPC_PATH, VERSION
from flagship.catalog import CAPABILITIES
from flagship.contracts import Domain, Outcome, Spending, Work
from flagship.observability import Telemetry, outgoing_headers
from flagship.protocols.mcp import RESULTS
from flagship.security import Binding, Claims, LinkAuth, Subject, outbound
from flagship.settings import Settings

TRANSIENT = {502, 503, 504}
TERMINAL = {
    a2a.TaskState.TASK_STATE_COMPLETED,
    a2a.TaskState.TASK_STATE_FAILED,
    a2a.TaskState.TASK_STATE_CANCELED,
    a2a.TaskState.TASK_STATE_REJECTED,
}


class TransientAgentError(Exception):
    """The SDK exchange encountered an eligible failure before task acceptance."""


def work_message(work: Work) -> a2a.Message:
    return a2a.Message(
        message_id=uuid4().hex,
        role=a2a.Role.ROLE_USER,
        parts=[a2a.Part(data=ParseDict(work.model_dump(mode="json"), Value()), media_type=MODE)],
    )


async def discover(http: httpx.AsyncClient, url: str) -> tuple[a2a.AgentCard, str]:
    card = await A2ACardResolver(http, url).get_agent_card(
        http_kwargs={"headers": outgoing_headers()},
    )
    # Never send a signed credential to a URL selected by a remote card.
    endpoint = f"{url}{RPC_PATH}"
    if not card.capabilities.streaming or not any(
        i.protocol_version == VERSION
        and i.protocol_binding == "JSONRPC"
        and i.url == endpoint
        and not i.tenant
        for i in card.supported_interfaces
    ):
        raise ValueError("Incompatible or untrusted Agent Card interface")
    return card, endpoint


def call_context() -> ClientCallContext:
    return ClientCallContext(
        service_parameters={
            **outgoing_headers(),
            "A2A-Version": VERSION,
        }
    )


async def attach_proof(request: httpx.Request) -> None:
    if request.method == "POST" and request.url.path == RPC_PATH and (link := outbound.get()):
        auth, claims = link
        binding = Binding.http(request.method, request.url.path, request.content)
        request.headers["authorization"] = f"Bearer {auth.sign(claims, binding)}"


def retryable(error: A2AError) -> bool:
    cause = error.__cause__
    return (
        isinstance(cause, (httpx.ConnectError, httpx.ConnectTimeout))
        or isinstance(cause, httpx.HTTPStatusError)
        and cause.response.status_code in TRANSIENT
        or isinstance(error, AgentCardResolutionError)
        and error.status_code in TRANSIENT
    )


def validate_outcome(result: Outcome, work: Work, domain: Domain, state: int) -> None:
    if result.skill != work.skill or result.agent != domain or result.task_id:
        raise ValueError("Mismatched execution result")
    if (result.error is None) == (result.evidence is None):
        raise ValueError("Expected exactly one result or error")
    if state == a2a.TaskState.TASK_STATE_COMPLETED and result.evidence:
        tool = CAPABILITIES[work.skill].tool
        expected = Spending if work.skill == "spending" else RESULTS[tool]
        planned = work.operation == "report" or (
            # A planned comparison succeeds only with that analysis, citing the primary evidence.
            result.analysis is not None
            and result.analysis.operation == work.operation
            and result.evidence in result.analysis.evidence
        )
        if planned and result.evidence.tool == tool and isinstance(result.evidence.data, expected):
            return
    if state == a2a.TaskState.TASK_STATE_FAILED and result.error:
        return
    raise ValueError("Mismatched terminal state or evidence")


class A2AAgents:
    def __init__(
        self,
        settings: Settings,
        auth: LinkAuth,
        http: httpx.AsyncClient,
        telemetry: Telemetry,
    ) -> None:
        self.settings = settings
        self.auth = auth
        self.http = http
        if attach_proof not in self.http.event_hooks["request"]:
            self.http.event_hooks["request"].append(attach_proof)
        self.telemetry = telemetry
        self.cards: dict[Domain, tuple[float, a2a.AgentCard, str]] = {}
        self.discover_locks = {
            domain: asyncio.Lock() for domain in settings.routing.enabled_domains
        }

    async def card(self, domain: Domain) -> tuple[a2a.AgentCard, str]:
        async with self.discover_locks[domain]:
            cached = self.cards.get(domain)
            if cached and cached[0] > time.monotonic():
                return cached[1], cached[2]
            card, endpoint = await discover(self.http, self.settings.urls[domain])
            self.cards[domain] = (time.monotonic() + 30, card, endpoint)
            return card, endpoint

    async def exchange(
        self,
        work: Work,
        domain: Domain,
        subject: Subject,
        deadline_ms: int,
        attempt_s: float,
        *,
        on_task: Callable[[str], None] | None = None,
    ) -> Outcome:
        task_id = ""
        state: int = a2a.TaskState.TASK_STATE_UNSPECIFIED
        result: Outcome | None = None
        transport: JsonRpcTransport | None = None
        claims = Claims(subject=subject, caller="gateway", audience=domain, deadline_ms=deadline_ms)
        pointer = outbound.set((self.auth, claims))
        with self.telemetry.span("a2a.delegate", {"agent": domain, "agent.skill": work.skill}):
            try:
                async with asyncio.timeout(attempt_s):
                    card, endpoint = await self.card(domain)
                    if work.skill not in {entry.id for entry in card.skills}:
                        return Outcome(skill=work.skill, agent=domain, error="agent_unavailable")
                    transport = JsonRpcTransport(self.http, card, endpoint, is_shared_httpx=True)
                    request = a2a.SendMessageRequest(message=work_message(work))
                    stream = transport.send_message_streaming(
                        request,
                        context=call_context(),
                    )
                    async with aclosing(stream):
                        async for event in stream:
                            if event.HasField("task"):
                                if task_id or not event.task.id:
                                    raise ValueError("Invalid task announcement")
                                task_id = event.task.id
                                state = event.task.status.state
                                if on_task:
                                    on_task(task_id)
                            elif event.HasField("artifact_update"):
                                update = event.artifact_update
                                if (
                                    not task_id
                                    or update.task_id != task_id
                                    or result is not None
                                    or len(update.artifact.parts) != 1
                                    or not update.artifact.parts[0].HasField("data")
                                    or not update.last_chunk
                                ):
                                    raise ValueError("Invalid task artifact")
                                result = Outcome.model_validate(
                                    MessageToDict(update.artifact.parts[0].data)
                                )
                            elif event.HasField("status_update"):
                                if not task_id or event.status_update.task_id != task_id:
                                    raise ValueError("Mismatched task")
                                state = event.status_update.status.state
                            else:
                                raise ValueError("Expected a task event")
                            if state in TERMINAL:
                                break
                    if state == a2a.TaskState.TASK_STATE_CANCELED:
                        return Outcome(
                            skill=work.skill, agent=domain, error="canceled", task_id=task_id
                        )
                    if not task_id or result is None:
                        raise ValueError("Missing outcome")
                    validate_outcome(result, work, domain, state)
                    return result.model_copy(update={"task_id": task_id})
            except TimeoutError:
                self.telemetry.timeouts.labels("a2a_attempt").inc()
                return Outcome(
                    skill=work.skill,
                    agent=domain,
                    error="deadline_exceeded",
                    task_id=task_id or None,
                )
            except A2AError as error:
                if not task_id and retryable(error):
                    raise TransientAgentError from error
                if isinstance(error, A2AClientTimeoutError) or isinstance(
                    error.__cause__, httpx.TimeoutException
                ):
                    self.telemetry.timeouts.labels("a2a_attempt").inc()
                    return Outcome(
                        skill=work.skill,
                        agent=domain,
                        error="deadline_exceeded",
                        task_id=task_id or None,
                    )
                return Outcome(skill=work.skill, agent=domain, error="agent_unavailable")
            except (ValidationError, ValueError):
                return Outcome(skill=work.skill, agent=domain, error="invalid_agent_response")
            finally:
                try:
                    if transport and task_id and state not in TERMINAL:
                        await self.cancel(transport, task_id, claims)
                finally:
                    outbound.reset(pointer)

    async def cancel(self, transport: JsonRpcTransport, task_id: str, claims: Claims) -> None:
        cleanup = min(claims.remaining(), self.settings.routing.cancel_ms / 1000)
        if cleanup <= 0:
            return
        try:
            async with asyncio.timeout(cleanup):
                await transport.cancel_task(
                    a2a.CancelTaskRequest(id=task_id),
                    context=call_context(),
                )
        except (A2AClientError, A2AError, TimeoutError):
            self.telemetry.event("cancel_unconfirmed")
