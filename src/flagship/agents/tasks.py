"""Bounded inactive task history over the SDK's owner-scoped in-memory store."""

import asyncio
import time
from collections import OrderedDict, defaultdict

from a2a.server.context import ServerCallContext
from a2a.server.tasks.inmemory_task_store import InMemoryTaskStore
from a2a.types import a2a_pb2 as a2a
from a2a.utils.constants import INTERRUPTED_TASK_STATES, TERMINAL_TASK_STATES


class BoundedTaskStore(InMemoryTaskStore):
    def __init__(self, capacity: int = 256, ttl_seconds: float = 900) -> None:
        super().__init__()
        self.capacity = capacity
        self.ttl_seconds = ttl_seconds
        self.inactive: dict[str, OrderedDict[str, float]] = defaultdict(OrderedDict)
        self.lock = asyncio.Lock()

    async def prune(self, context: ServerCallContext) -> None:
        entries = self.inactive[context.user.user_name]
        now = time.monotonic()
        while entries:
            task_id, expiry = next(iter(entries.items()))
            if expiry > now and len(entries) <= self.capacity:
                break
            await super().delete(task_id, context)
            entries.pop(task_id)

    async def save(self, task: a2a.Task, context: ServerCallContext) -> None:
        async with self.lock:
            await super().save(task, context)
            entries = self.inactive[context.user.user_name]
            if task.status.state in TERMINAL_TASK_STATES | INTERRUPTED_TASK_STATES:
                entries[task.id] = time.monotonic() + self.ttl_seconds
                entries.move_to_end(task.id)
            else:
                entries.pop(task.id, None)
            await self.prune(context)

    async def get(self, task_id: str, context: ServerCallContext) -> a2a.Task | None:
        async with self.lock:
            await self.prune(context)
            return await super().get(task_id, context)

    async def list(
        self,
        params: a2a.ListTasksRequest,
        context: ServerCallContext,
    ) -> a2a.ListTasksResponse:
        async with self.lock:
            await self.prune(context)
            return await super().list(params, context)

    async def delete(self, task_id: str, context: ServerCallContext) -> None:
        async with self.lock:
            await super().delete(task_id, context)
            self.inactive[context.user.user_name].pop(task_id, None)
