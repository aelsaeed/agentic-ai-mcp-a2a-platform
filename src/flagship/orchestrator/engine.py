"""Typed orchestration with a single retry owner and per-request fan-out."""

import asyncio
import random
import time
from dataclasses import dataclass
from typing import Literal, TypedDict

from flagship.catalog import CAPABILITIES
from flagship.contracts import Answer, Ask, Outcome, Work
from flagship.model_providers import Model, ModelError
from flagship.observability import Telemetry, correlation, trace_id
from flagship.policies import bind, guard, requests_balance_comparison, suspicious
from flagship.protocols.a2a import A2AAgents, TransientAgentError
from flagship.security import Subject
from flagship.settings import RoutingPolicy


class Identifiers(TypedDict):
    correlation_id: str
    trace_id: str


@dataclass(frozen=True)
class Budget:
    deadline_ms: int
    expires_at: float
    reserve_s: float

    def remaining(self, *, reserve: bool = True) -> float:
        return max(0.0, self.expires_at - time.monotonic() - (self.reserve_s if reserve else 0.0))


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
        *,
        reason_accounts: bool = False,
    ) -> None:
        self.reason_accounts = reason_accounts
        self.routing = routing
        self.model = model
        self.agents = agents
        self.telemetry = telemetry

    async def delegate(self, work: Work, subject: Subject, budget: Budget) -> Outcome:
        policy = self.routing
        domain = CAPABILITIES[work.skill].domain
        attempts = 0
        error = "agent_unavailable"
        for index in range(policy.retries + 1):
            remaining = budget.remaining()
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
                    budget.deadline_ms,
                    min(remaining, policy.attempt_ms / 1000),
                )
                return outcome.model_copy(update={"attempts": attempts})
            except TransientAgentError:
                if index < policy.retries:
                    available = budget.remaining() - 0.02
                    if available <= 0:
                        error = "deadline_exceeded"
                        break
                    delay = random.uniform(0, policy.retry_base_ms * (2**index) / 1000)
                    await asyncio.sleep(min(delay, available))
        return Outcome.model_validate(
            {"skill": work.skill, "agent": domain, "error": error, "attempts": attempts}
        )

    async def ask(self, request: Ask, subject: Subject) -> Answer:
        total_ms = request.timeout_ms or self.routing.default_timeout_ms
        budget = Budget(
            deadline_ms=int(time.time() * 1000) + total_ms,
            expires_at=time.monotonic() + total_ms / 1000,
            reserve_s=min(self.routing.cancel_ms, total_ms / 3) / 1000,
        )
        details = Identifiers(correlation_id=correlation.get(), trace_id=trace_id())
        with self.telemetry.span("route.plan"):
            if suspicious(request.prompt):
                self.telemetry.event("prompt_policy_signal")
            decision = guard(request.prompt)
            if decision is not None:
                return Answer(status=decision.status, message=decision.message, **details)
            try:
                async with asyncio.timeout(budget.remaining()):
                    plan = await self.model.plan(request.prompt)
            except TimeoutError:
                self.telemetry.timeouts.labels("planner").inc()
                return Answer(
                    status="failed",
                    message="The planning deadline expired.",
                    error="deadline_exceeded",
                    **details,
                )
            except ModelError as error:
                self.telemetry.failure("model_failure", error)
                return Answer(
                    status="failed",
                    message="The configured model could not classify this request.",
                    error="model_error",
                    **details,
                )
            intents = plan.intents
            if plan.disposition != "route":
                status: Literal["clarification_required", "unsupported"] = (
                    "clarification_required" if plan.disposition == "clarify" else "unsupported"
                )
                message = (
                    "What specific information would you like to read?"
                    if status == "clarification_required"
                    else "This request is outside Harbor's read-only skills."
                )
                return Answer(status=status, message=message, **details)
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
        if self.reason_accounts and requests_balance_comparison(request.prompt):
            work = [
                item.model_copy(update={"query": request.prompt})
                if item.skill == "balance"
                else item
                for item in work
            ]
        gate = asyncio.Semaphore(self.routing.parallel)

        async def delegate(item: Work) -> Outcome:
            async with gate:
                domain = CAPABILITIES[item.skill].domain
                if domain not in self.routing.enabled_domains:
                    return Outcome(
                        skill=item.skill, agent=domain, attempts=0, error="agent_unavailable"
                    )
                with self.telemetry.span("route.branch", {"agent.skill": item.skill}):
                    try:
                        outcome = await self.delegate(item, subject, budget)
                    except Exception as error:
                        self.telemetry.failure("agent_unexpected_error", error)
                        return Outcome(skill=item.skill, agent=domain, error="agent_unavailable")
                    if outcome.error:
                        self.telemetry.failure(outcome.error)
                    return outcome

        tasks: list[asyncio.Task[Outcome]] = []
        try:
            async with asyncio.timeout(budget.remaining(reserve=False)):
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
        if results and all(item.error == "clarification_required" for item in results):
            return Answer(
                status="clarification_required",
                message="Provide a more specific account request.",
                requested_skills=intents,
                results=results,
                **details,
            )
        aggregate: Literal["ok", "partial", "failed"] = (
            "ok" if successes == len(results) else "partial" if successes else "failed"
        )
        return Answer(
            status=aggregate,
            message=MESSAGES[aggregate],
            requested_skills=intents,
            results=results,
            **details,
        )
