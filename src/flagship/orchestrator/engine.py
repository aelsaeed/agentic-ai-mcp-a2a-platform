"""Typed orchestration with a single retry owner and per-request fan-out."""

import asyncio
import random
import time
from typing import Literal, TypedDict

from flagship.catalog import CAPABILITIES
from flagship.contracts import Answer, Ask, Outcome, Work
from flagship.model_providers import Model, ModelError
from flagship.observability import Telemetry, correlation, trace_id
from flagship.policies import bind, guard
from flagship.protocols.a2a import A2AAgents, TransientAgentError
from flagship.security import Subject
from flagship.settings import RoutingPolicy


class Identifiers(TypedDict):
    correlation_id: str
    trace_id: str


MESSAGES = {
    "ok": "Retrieved the requested synthetic information.",
    "partial": "Some information was retrieved. See the results for unavailable items.",
    "failed": "The requested information could not be retrieved.",
}


class Orchestrator:
    def __init__(
        self,
        routing: RoutingPolicy,
        model: Model,
        agents: A2AAgents,
        telemetry: Telemetry,
    ) -> None:
        self.routing = routing
        self.model = model
        self.agents = agents
        self.telemetry = telemetry

    async def delegate(self, work: Work, subject: Subject, deadline_ms: int) -> Outcome:
        policy = self.routing
        domain = CAPABILITIES[work.skill].domain
        attempts = 0
        error = "agent_unavailable"
        for index in range(policy.retries + 1):
            remaining = deadline_ms / 1000 - time.time() - policy.cancel_ms / 1000
            if remaining <= 0.02:
                error = "deadline_exceeded"
                break
            if index:
                self.telemetry.retries.labels(domain).inc()
            attempts += 1
            try:
                outcome = await self.agents.exchange(
                    work,
                    domain,
                    subject,
                    deadline_ms,
                    min(remaining, policy.attempt_ms / 1000),
                )
                return outcome.model_copy(update={"attempts": attempts})
            except TransientAgentError:
                delay = random.uniform(0, 0.025 * (2**index))
                if index < policy.retries:
                    await asyncio.sleep(min(delay, max(0.0, remaining / 2)))
        return Outcome.model_validate(
            {"skill": work.skill, "agent": domain, "error": error, "attempts": attempts}
        )

    async def ask(self, request: Ask, subject: Subject) -> Answer:
        budget = request.timeout_ms or self.routing.default_timeout_ms
        deadline = int(time.time() * 1000) + budget
        details = Identifiers(correlation_id=correlation.get(), trace_id=trace_id())
        with self.telemetry.span("route.plan"):
            decision = guard(request.prompt, subject)
            if decision is not None:
                return Answer(status=decision.status, message=decision.message, **details)
            try:
                async with asyncio.timeout(max(0.001, (budget - self.routing.cancel_ms) / 1000)):
                    intents = await self.model.intents(request.prompt)
            except TimeoutError:
                self.telemetry.timeouts.labels("planner").inc()
                return Answer(
                    status="failed",
                    message="The planning deadline expired.",
                    error="deadline_exceeded",
                    **details,
                )
            except ModelError:
                self.telemetry.event("model_failure")
                return Answer(
                    status="failed",
                    message="The configured model could not classify this request.",
                    error="model_error",
                    **details,
                )
            if len(intents) > self.routing.max_skills:
                return Answer(
                    status="clarification_required",
                    message="Ask for fewer items in one request.",
                    requested_skills=intents,
                    **details,
                )
            work, decision = bind(request.prompt, intents)
            if decision is not None:
                return Answer(
                    status=decision.status,
                    message=decision.message,
                    requested_skills=intents,
                    **details,
                )
        gate = asyncio.Semaphore(self.routing.parallel)

        async def delegate(item: Work) -> Outcome:
            async with gate:
                domain = CAPABILITIES[item.skill].domain
                if domain not in self.routing.enabled_domains:
                    return Outcome(
                        skill=item.skill, agent=domain, attempts=0, error="agent_unavailable"
                    )
                return await self.delegate(item, subject, deadline)

        tasks: list[asyncio.Task[Outcome]] = []
        try:
            async with asyncio.timeout(max(0, deadline / 1000 - time.time())):
                async with asyncio.TaskGroup() as group:
                    tasks = [group.create_task(delegate(item)) for item in work]
        except TimeoutError:
            self.telemetry.timeouts.labels("gateway").inc()
        results = [
            task.result()
            if not task.cancelled()
            else Outcome(
                skill=item.skill,
                agent=CAPABILITIES[item.skill].domain,
                error="deadline_exceeded",
                attempts=0,
            )
            for item, task in zip(work, tasks, strict=True)
        ]
        for result in results:
            self.telemetry.routing.labels(result.skill, result.error or "ok").inc()
        successes = sum(result.error is None for result in results)
        status: Literal["ok", "partial", "failed"] = (
            "ok" if successes == len(results) else "partial" if successes else "failed"
        )
        return Answer(
            status=status,
            message=MESSAGES[status],
            requested_skills=intents,
            results=results,
            **details,
        )
