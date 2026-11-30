"""Independent A2A domain services using the official JSON-RPC server."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

import httpx
import httpx2
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.context import ServerCallContext
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandlerV2
from a2a.server.routes.agent_card_routes import create_agent_card_routes
from a2a.server.routes.common import ServerCallContextBuilder, StarletteUser
from a2a.server.routes.jsonrpc_routes import create_jsonrpc_routes
from a2a.server.tasks.task_updater import TaskUpdater
from a2a.types import a2a_pb2 as a2a
from google.protobuf.json_format import MessageToDict, ParseDict
from google.protobuf.struct_pb2 import Value
from pydantic import TypeAdapter, ValidationError
from starlette.applications import Starlette
from starlette.authentication import SimpleUser
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route
from starlette.types import ASGIApp

from flagship.agents.reasoning import AccountsReasoner
from flagship.agents.tasks import BoundedTaskStore
from flagship.agents.text import EXAMPLES, render, text_work
from flagship.catalog import CAPABILITIES
from flagship.contracts import Ask, Domain, Outcome, Skill, Work
from flagship.http import BodyLimit, LinkBoundary, close_telemetry
from flagship.model_providers import ModelError, OpenAICompatible, model_provider
from flagship.observability import Observe, Telemetry
from flagship.policies import PRIVATE_SKILLS, offline_comparison, third_party_signal
from flagship.protocols.mcp import McpTools, attach_headers
from flagship.security import LinkAuth, identity
from flagship.settings import Settings

RPC_PATH = "/a2a"
VERSION = "1.0"
MODE = "application/json"


def make_card(domain: Domain, url: str) -> a2a.AgentCard:
    return a2a.AgentCard(
        name=f"Harbor {domain.title()}",
        description=f"Read-only synthetic {domain} workflows.",
        version="0.1.0",
        supported_interfaces=[
            a2a.AgentInterface(
                protocol_binding="JSONRPC", url=f"{url}{RPC_PATH}", protocol_version=VERSION
            ),
        ],
        capabilities=a2a.AgentCapabilities(streaming=True),
        default_input_modes=[MODE, "text/plain"],
        default_output_modes=[MODE, "text/plain"],
        security_schemes={
            "serviceBearer": a2a.SecurityScheme(
                http_auth_security_scheme=a2a.HTTPAuthSecurityScheme(
                    scheme="bearer",
                    bearer_format="Harbor Ed25519 workload JWT",
                    description=(
                        "Operator-provisioned Harbor link proof. Sign each request with a fresh "
                        "nonce and bind the proof to its HTTP method, path and exact body digest."
                    ),
                )
            ),
        },
        security_requirements=[
            a2a.SecurityRequirement(
                schemes={"serviceBearer": a2a.StringList()},
            )
        ],
        skills=[
            a2a.AgentSkill(
                id=skill,
                name=definition.title,
                description=f"{definition.title} for the authenticated customer.",
                tags=[domain],
                examples=[EXAMPLES[skill]],
            )
            for skill, definition in CAPABILITIES.items()
            if definition.domain == domain
        ],
    )


class AuthenticatedContext(ServerCallContextBuilder):
    def build(self, request: Request) -> ServerCallContext:
        claims = identity.get()
        return ServerCallContext(
            user=StarletteUser(SimpleUser(claims.subject)),
            state={
                "claims": claims,
                "headers": {"a2a-version": request.headers.get("a2a-version", "")},
            },
        )


class DomainExecutor(AgentExecutor):
    def __init__(
        self, domain: Domain, tools: McpTools, settings: Settings, telemetry: Telemetry
    ) -> None:
        self.domain = domain
        self.tools = tools
        self.settings = settings
        self.telemetry = telemetry
        self.active = asyncio.Semaphore(settings.routing.concurrency)
        self.reasoner: AccountsReasoner | None = None

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        assert context.task_id and context.context_id and context.call_context
        updater = TaskUpdater(event_queue, context.task_id, context.context_id)
        current = context.current_task
        if current is None:
            await event_queue.enqueue_event(
                a2a.Task(
                    id=context.task_id,
                    context_id=context.context_id,
                    status=a2a.TaskStatus(state=a2a.TaskState.TASK_STATE_SUBMITTED),
                )
            )
        request = context.message
        claims = context.call_context.state["claims"]
        generic = False
        try:
            if request is None or len(request.parts) != 1:
                raise ValueError("Expected one text or structured part")
            part = request.parts[0]
            generic = part.HasField("text")
            if generic:
                text = Ask(prompt=part.text).prompt
                pending: Skill | None = None
                if current is not None:
                    if current.status.state != a2a.TaskState.TASK_STATE_INPUT_REQUIRED:
                        raise ValueError("Only interrupted text tasks can be resumed")
                    label = current.metadata.fields.get("harbor.pending_skill")
                    if label and label.string_value:
                        pending = TypeAdapter(Skill).validate_python(label.string_value)
                selected, decision, next_skill = text_work(text, self.domain, pending)
                if decision:
                    message = updater.new_agent_message([a2a.Part(text=decision.message)])
                    if decision.status == "clarification_required":
                        await updater.update_status(
                            a2a.TaskState.TASK_STATE_INPUT_REQUIRED,
                            message=message,
                            metadata={"harbor.pending_skill": next_skill or ""},
                        )
                    else:
                        await updater.reject(message)
                    return
                if selected is None:
                    raise ValueError("Expected a single supported skill")
                work = selected
                unbound = work.skill in PRIVATE_SKILLS and not (work.account_id or work.payment_id)
                third_party = third_party_signal(text, [work.skill])
                comparison = offline_comparison(text, [work.skill])
                if self.reasoner and unbound:
                    # In model mode, one narrow semantic judgement replaces keyword rules
                    # for whose records these are and whether accounts are being compared.
                    async with asyncio.timeout(claims.remaining()):
                        facets = await self.reasoner.model.facets(text)
                    third_party = third_party or facets.reference == "other_person"
                    comparison = facets.comparison
                if third_party and unbound:
                    # The same rule as the gateway: never answer with the caller's records.
                    await updater.update_status(
                        a2a.TaskState.TASK_STATE_INPUT_REQUIRED,
                        message=updater.new_agent_message(
                            [
                                a2a.Part(
                                    text="Harbor reads only your own records. Name one of "
                                    "your account or payment IDs."
                                )
                            ]
                        ),
                        metadata={"harbor.pending_skill": work.skill},
                    )
                    return
                if comparison != "none" and work.skill in ("balance", "account_list") and unbound:
                    # Offline agents have no reasoner, so execution declines the comparison
                    # rather than answering with a single account read.
                    work = Work(skill="balance", query=text, operation=comparison)
            elif part.HasField("data") and current is None:
                work = Work.model_validate(MessageToDict(part.data))
            else:
                raise ValueError("Unsupported message part")
            if CAPABILITIES[work.skill].domain != self.domain:
                raise ValueError("Skill is outside this domain")
        except (ValidationError, ValueError, ModelError, TimeoutError):
            await updater.reject(
                updater.new_agent_message([a2a.Part(text="Unsupported or invalid request.")])
            )
            return

        with self.telemetry.span("agent.execute", {"agent.skill": work.skill}):
            await updater.start_work()
            try:
                async with asyncio.timeout(claims.remaining()), self.active:
                    if (
                        self.settings.fault_target == self.domain
                        and self.settings.fault_kind == "delay"
                    ):
                        await asyncio.sleep(self.settings.fault_delay_ms / 1000)
                    if work.operation != "report" and self.reasoner:
                        result = await self.reasoner.execute(work, claims)
                    elif work.operation != "report":
                        # Never answer a planned comparison with a plain single-account read.
                        result = Outcome(skill=work.skill, agent=self.domain, error="unsupported")
                    else:
                        result = await self.tools.use(work, claims)
            except TimeoutError:
                self.telemetry.timeouts.labels("agent").inc()
                result = Outcome(skill=work.skill, agent=self.domain, error="deadline_exceeded")
            if result.error:
                self.telemetry.failure(result.error)
            if generic and result.error == "unsupported":
                await updater.reject(
                    updater.new_agent_message([a2a.Part(text="Unsupported request.")])
                )
                return
            if generic and result.error == "clarification_required":
                follow_up = updater.new_agent_message(
                    [a2a.Part(text="Which account should I use?")]
                )
                await updater.update_status(
                    a2a.TaskState.TASK_STATE_INPUT_REQUIRED,
                    message=follow_up,
                    metadata={"harbor.pending_skill": work.skill},
                )
                return
            parts = [
                a2a.Part(data=ParseDict(result.model_dump(mode="json"), Value()), media_type=MODE)
            ]
            if generic and result.evidence:
                parts.append(
                    a2a.Part(
                        text=result.analysis.summary
                        if result.analysis
                        else render(result.evidence),
                        media_type="text/plain",
                    )
                )
            await updater.add_artifact(parts, name="outcome", last_chunk=True)
            terminal = updater.complete if result.error is None else updater.failed
            await terminal()
            self.telemetry.event("agent_outcome", skill=work.skill, result=result.error or "ok")

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        assert context.task_id and context.context_id
        await TaskUpdater(event_queue, context.task_id, context.context_id).cancel()
        self.telemetry.event("agent_canceled")


def create_agent(domain: Domain, settings: Settings, telemetry: Telemetry) -> ASGIApp:
    auth = LinkAuth(domain, settings.mode == "demo", settings.credentials_path)
    http = httpx2.AsyncClient(
        trust_env=False,
        timeout=None,
        event_hooks={"request": [attach_headers]},
        limits=httpx2.Limits(max_connections=settings.routing.concurrency),
    )
    checks = httpx.AsyncClient(trust_env=False, timeout=0.5)
    tools = McpTools(settings.urls["mcp"], domain, auth, http, telemetry)
    card = make_card(domain, settings.urls[domain])
    executor = DomainExecutor(domain, tools, settings, telemetry)
    handler = DefaultRequestHandlerV2(
        agent_executor=executor,
        task_store=BoundedTaskStore(),
        agent_card=card,
        interrupted_task_timeout=60,
    )

    async def ready(request: Request) -> Response:
        try:
            response = await checks.get(f"{settings.urls['mcp']}/readyz")
            ok = response.is_success
        except httpx.HTTPError:
            ok = False
        return JSONResponse({"status": "ready" if ok else "not_ready"}, 200 if ok else 503)

    @asynccontextmanager
    async def lifespan(app: Starlette) -> AsyncIterator[None]:
        async with close_telemetry(telemetry), http, checks:
            if domain == "accounts" and settings.model_mode == "openai":
                async with model_provider(settings, telemetry) as model:
                    assert isinstance(model, OpenAICompatible)
                    executor.reasoner = AccountsReasoner(model, tools, telemetry)
                    yield
            else:
                yield

    app = Starlette(
        routes=[
            *telemetry.routes(),
            Route("/readyz", ready),
            *create_agent_card_routes(card),
            *create_jsonrpc_routes(
                handler, RPC_PATH, AuthenticatedContext(), shutdown_grace_period=1
            ),
        ],
        lifespan=lifespan,
    )
    host = urlsplit(settings.urls[domain]).netloc
    observed = Observe(
        app, telemetry, {RPC_PATH: "a2a.rpc", "/.well-known/agent-card.json": "a2a.card"}
    )
    return BodyLimit(
        LinkBoundary(observed, auth, domain, RPC_PATH, [host], settings, telemetry), RPC_PATH
    )
