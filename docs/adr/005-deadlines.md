# 005 Deadlines and retries

Status accepted for Harbor V2. Date 29 November 2026.

## Context

A fixed HTTP timeout undercut longer configured attempts.

## Decision

Use monotonic gateway deadlines, a signed downstream absolute deadline, explicit connection limits and bounded pre-acceptance retries.

## Alternatives

Retries at all layers could amplify failures. A blanket per-packet timeout would mask request budgets.

## Consequences

Hosts need synchronized clocks. Late cancellation is best effort and never redispatches an observed task.
