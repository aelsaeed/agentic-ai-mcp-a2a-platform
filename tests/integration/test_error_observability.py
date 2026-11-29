import asyncio
import logging

import httpx
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode

from flagship.observability import Telemetry
from flagship.protocols.a2a import A2AAgents
from flagship.runtime import ROLES
from tests.e2e.test_gateway import ask
from tests.wire import services


async def test_failed_trace_has_safe_type_and_keeps_correlation(monkeypatch, caplog) -> None:
    caplog.set_level(logging.INFO, logger="flagship")
    exporter = InMemorySpanExporter()
    meters = {role: Telemetry(role, exporter) for role in ROLES}
    exchange = A2AAgents.exchange

    async def injected(self, work, *args, **kwargs):
        if work.skill == "payment_limits":
            raise RuntimeError("sensitive context sentinel")
        return await exchange(self, work, *args, **kwargs)

    monkeypatch.setattr(A2AAgents, "exchange", injected)
    async with (
        services(telemetry=meters) as live,
        httpx.AsyncClient(
            base_url=live.settings.urls["gateway"],
            trust_env=False,
        ) as http,
    ):
        answer = await ask(http, "Show my balance and payment limits")
        assert answer.status == "partial"
        for telemetry in meters.values():
            await asyncio.to_thread(telemetry.provider.force_flush)
        errors = [
            span
            for span in exporter.get_finished_spans()
            if span.status.status_code is StatusCode.ERROR
        ]
        span = next(item for item in errors if item.name == "route.branch")
        assert span.attributes["error.type"] == "RuntimeError"
        assert f"{span.context.trace_id:032x}" == answer.trace_id
        event = next(record for record in caplog.records if record.msg == "agent_unexpected_error")
        assert event.fields["correlation_id"] == answer.correlation_id
        assert "sensitive context sentinel" not in caplog.text
        assert "sentinel" not in str(span.attributes)
