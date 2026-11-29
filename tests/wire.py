"""Test convenience wrapper around the real TCP service runner."""

from collections.abc import AsyncIterator, Iterable
from contextlib import asynccontextmanager
from dataclasses import dataclass

from flagship.observability import Telemetry
from flagship.runtime import ROLES, running
from flagship.security import Service
from flagship.settings import Settings


@dataclass
class Stack:
    settings: Settings
    telemetry: dict[Service, Telemetry]


@asynccontextmanager
async def services(
    settings: Settings | None = None,
    *,
    roles: Iterable[Service] = ROLES,
    telemetry: dict[Service, Telemetry] | None = None,
) -> AsyncIterator[Stack]:
    roles = tuple(roles)
    telemetry = telemetry or {role: Telemetry(role) for role in roles}
    async with running(
        settings or Settings(mode="demo"), roles=roles, ephemeral=True, telemetry=telemetry
    ) as live:
        yield Stack(live, telemetry)
