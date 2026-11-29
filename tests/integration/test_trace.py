import asyncio

import httpx
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from flagship.contracts import Answer
from flagship.observability import Telemetry
from flagship.runtime import ROLES
from tests.wire import services


async def test_trace_crosses_all_services_with_parent_links_and_correlation_headers() -> None:
    exporter = InMemorySpanExporter()
    services_telemetry = {name: Telemetry(name, exporter) for name in ROLES}
    request_id = "a" * 32
    async with (
        services(telemetry=services_telemetry) as stack,
        httpx.AsyncClient(
            trust_env=False,
        ) as http,
    ):
        reply = await http.post(
            f"{stack.settings.urls['gateway']}/v1/ask",
            headers={
                "authorization": "Bearer demo-alex",
                "x-correlation-id": request_id,
                "traceparent": "00-11111111111111111111111111111111-2222222222222222-01",
            },
            json={"prompt": "Balance, payment limits, and Harbor Savings"},
        )
        answer = Answer.model_validate(reply.json())
        assert answer.status == "ok"
        assert reply.headers["x-trace-id"] == answer.trace_id
        assert reply.headers["x-correlation-id"] == answer.correlation_id != request_id
        for telemetry in services_telemetry.values():
            await asyncio.to_thread(telemetry.provider.force_flush)
        spans = [
            span
            for span in exporter.get_finished_spans()
            if span.context.trace_id == int(answer.trace_id, 16)
        ]
        assert {span.resource.attributes["service.name"] for span in spans} == set(ROLES)
        by_id = {span.context.span_id: span for span in spans}
        root = next(span for span in spans if span.parent is None)
        assert root.name == "gateway.ask"
        assert len(root.links) == 1 and root.links[0].context.trace_id == int("1" * 32, 16)
        for span in spans:
            if span.name == "a2a.rpc":
                assert by_id[span.parent.span_id].name == "a2a.delegate"
            if span.name == "mcp.rpc":
                assert by_id[span.parent.span_id].name == "mcp.client"
            if span.name.startswith("tool."):
                assert by_id[span.parent.span_id].name == "mcp.rpc"
            assert "AC-1001" not in str(span.attributes)
        assert sum(span.name.startswith("tool.") for span in spans) == 3
        metrics = await http.get(f"{stack.settings.urls['mcp']}/metrics")
        assert (
            'flagship_tool_seconds_count{result="ok",tool="get_account_balance"} 1.0'
            in metrics.text
        )
