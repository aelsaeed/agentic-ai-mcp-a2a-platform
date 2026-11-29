import httpx

from tests.e2e.test_gateway import ask
from tests.wire import services


async def test_mcp_warm_invocation_is_one_request_and_cache_is_subject_scoped() -> None:
    async with (
        services() as stack,
        httpx.AsyncClient(
            base_url=stack.settings.urls["gateway"],
            trust_env=False,
        ) as http,
    ):
        series = stack.telemetry["mcp"].registry
        labels = {"operation": "mcp.rpc", "result": "200"}
        assert (await ask(http, "Show my balance")).status == "ok"
        assert series.get_sample_value("flagship_requests_total", labels) == 2
        assert (await ask(http, "Show my balance")).status == "ok"
        assert series.get_sample_value("flagship_requests_total", labels) == 3
        reply = await http.post(
            "/v1/ask",
            json={"prompt": "Show my balance"},
            headers={"authorization": "Bearer demo-jamie"},
        )
        assert reply.json()["results"][0]["evidence"]["data"]["available_cents"] == 70215
        assert series.get_sample_value("flagship_requests_total", labels) == 5
