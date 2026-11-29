# 002 Central coordination

Status accepted for Harbor V2. Date 29 November 2026.

## Context

A request can span domains with different failure profiles.

## Decision

The gateway owns budgets, intent routing, eligible retries and aggregation. Agents own domain tasks.

## Alternatives

Peer delegation would distribute coordination and complicate deadline and identity reasoning.

## Consequences

A gateway outage remains a shared failure mode. Successful siblings survive an ordinary branch error.
