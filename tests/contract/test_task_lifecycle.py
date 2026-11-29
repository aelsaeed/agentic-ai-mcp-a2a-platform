import time
from contextlib import aclosing

import httpx
import pytest
from a2a.client.transports.jsonrpc import JsonRpcTransport
from a2a.types import a2a_pb2 as a2a
from a2a.utils.errors import TaskNotFoundError

from flagship.contracts import Work
from flagship.protocols.a2a import call_context, discover, work_message
from flagship.security import Claims, LinkAuth
from flagship.settings import Settings
from tests.wire import services


async def test_streamed_work_can_be_canceled_by_owner_over_a2a() -> None:
    settings = Settings(
        faults=True, fault_target="accounts", fault_kind="delay", fault_delay_ms=2000
    )
    async with (
        services(settings, roles=("mcp", "accounts")) as stack,
        httpx.AsyncClient(
            trust_env=False,
        ) as http,
    ):
        card, url = await discover(http, stack.settings.urls["accounts"])
        assert {skill.id for skill in card.skills} == {
            "account_list",
            "balance",
            "transactions",
            "spending",
        }
        auth = LinkAuth("gateway", True)
        deadline = int(time.time() * 1000) + 5500
        alex = call_context(
            auth,
            Claims(
                subject="demo-alex", caller="gateway", audience="accounts", deadline_ms=deadline
            ),
        )
        jamie = call_context(
            auth,
            Claims(
                subject="demo-jamie", caller="gateway", audience="accounts", deadline_ms=deadline
            ),
        )
        transport = JsonRpcTransport(http, card, url, is_shared_httpx=True)
        stream = transport.send_message_streaming(
            a2a.SendMessageRequest(
                message=work_message(Work(skill="transactions")),
            ),
            context=alex,
        )
        async with aclosing(stream):
            first = await anext(stream)
            assert first.task.status.state == a2a.TaskState.TASK_STATE_SUBMITTED
            task_id = first.task.id
            working = await anext(stream)
            assert working.status_update.status.state == a2a.TaskState.TASK_STATE_WORKING
            with pytest.raises(TaskNotFoundError):
                await transport.get_task(
                    a2a.GetTaskRequest(id=task_id, tenant="demo-alex"), context=jamie
                )
            with pytest.raises(TaskNotFoundError):
                await transport.cancel_task(a2a.CancelTaskRequest(id=task_id), context=jamie)
            assert not (await transport.list_tasks(a2a.ListTasksRequest(), context=jamie)).tasks
            canceled = await transport.cancel_task(a2a.CancelTaskRequest(id=task_id), context=alex)
            assert canceled.status.state == a2a.TaskState.TASK_STATE_CANCELED
            terminal = [event async for event in stream]
            assert not any(event.HasField("artifact_update") for event in terminal)
            kept = await transport.get_task(a2a.GetTaskRequest(id=task_id), context=alex)
            assert kept.status.state == a2a.TaskState.TASK_STATE_CANCELED
