import asyncio

import httpx

from flagship.contracts import Answer, Balance
from tests.wire import services


async def test_interleaved_customer_reads_preserve_typed_rows_under_load() -> None:
    async with (
        services() as stack,
        httpx.AsyncClient(
            base_url=stack.settings.urls["gateway"],
            trust_env=False,
        ) as http,
    ):
        gate = asyncio.Semaphore(12)

        async def read(index: int) -> None:
            first = index % 2 == 0
            alias = "demo-alex" if first else "demo-jamie"
            own, foreign = ("AC-1002", "AC-2002") if first else ("AC-2002", "AC-1002")
            expected = 840000 if first else 420000
            account = own if index % 5 else foreign
            async with gate:
                reply = await http.post(
                    "/v1/ask",
                    json={"prompt": f"Show the balance of {account}"},
                    headers={"authorization": f"Bearer {alias}"},
                )
            reply.raise_for_status()
            answer = Answer.model_validate(reply.json())
            outcome = answer.results[0]
            if account == foreign:
                assert outcome.error == "not_available" and outcome.evidence is None
            else:
                assert outcome.error is None and outcome.evidence
                data = outcome.evidence.data
                assert isinstance(data, Balance) and data.account.account_id == own
                assert data.available_cents == expected

        await asyncio.gather(*(read(index) for index in range(60)))
