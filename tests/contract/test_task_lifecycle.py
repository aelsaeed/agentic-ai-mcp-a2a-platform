import time

import httpx

from flagship.fixtures import PRIMARY_CUSTOMER, SECONDARY_CUSTOMER
from flagship.security import Binding, Claims, LinkAuth
from flagship.settings import Settings
from tests.contract.test_generic_client import body, message
from tests.wire import services


async def test_streamed_work_can_be_canceled_by_owner_over_a2a() -> None:
    settings = Settings(
        faults=True,
        mode="demo",
        fault_target="accounts",
        fault_kind="delay",
        fault_delay_ms=2000,
    )
    async with (
        services(settings, roles=("mcp", "accounts")) as stack,
        httpx.AsyncClient(
            trust_env=False,
        ) as http,
    ):
        endpoint = stack.settings.urls["accounts"] + "/a2a"
        auth = LinkAuth("gateway", True)

        def headers(payload: bytes, subject: str = PRIMARY_CUSTOMER) -> dict[str, str]:
            claims = Claims(
                subject=subject,
                caller="gateway",
                audience="accounts",
                deadline_ms=int(time.time() * 1000) + 5500,
            )
            proof = auth.sign(claims, Binding.http("POST", "/a2a", payload))
            return {
                "authorization": f"Bearer {proof}",
                "a2a-version": "1.0",
                "content-type": "application/json",
                "accept": "text/event-stream",
            }

        payload = body(
            "SendStreamingMessage", message=message({"text": "Show recent transactions"})
        )
        async with http.stream(
            "POST", endpoint, content=payload, headers=headers(payload)
        ) as stream:
            import json

            events = (
                json.loads(line[6:])["result"]
                async for line in stream.aiter_lines()
                if line.startswith("data: ")
            )
            submitted = (await anext(events))["task"]
            assert submitted["status"]["state"] == "TASK_STATE_SUBMITTED"
            assert (await anext(events))["statusUpdate"]["status"]["state"] == "TASK_STATE_WORKING"
            task_id = submitted["id"]
            for method in ("GetTask", "CancelTask"):
                request = body(method, id=task_id)
                denied = await http.post(
                    endpoint, content=request, headers=headers(request, SECONDARY_CUSTOMER)
                )
                assert "error" in denied.json()
            request = body("ListTasks")
            result = await http.post(
                endpoint, content=request, headers=headers(request, SECONDARY_CUSTOMER)
            )
            assert not result.json()["result"]["tasks"]

            cancel = body("CancelTask", id=task_id)
            result = await http.post(endpoint, content=cancel, headers=headers(cancel))
            assert result.json()["result"]["status"]["state"] == "TASK_STATE_CANCELED"
            assert not any("artifactUpdate" in event for event in [item async for item in events])
            query = body("GetTask", id=task_id)
            stored = await http.post(endpoint, content=query, headers=headers(query))
            assert stored.json()["result"]["status"]["state"] == "TASK_STATE_CANCELED"
