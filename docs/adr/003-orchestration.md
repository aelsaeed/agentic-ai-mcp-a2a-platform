# 003 Typed orchestration

Status accepted for Harbor V2. Date 29 November 2026.

## Context

The offline path uses a single fan-out and fan-in, while Accounts can perform a bounded local loop.

## Decision

Use Python task groups, typed actions and ordinary control flow.

## Alternatives

A graph engine could supply persistence and orchestration primitives if the workload requires them.

## Consequences

The current flow has no additional framework dependency. Cross-replica task state would require a deliberate design.
