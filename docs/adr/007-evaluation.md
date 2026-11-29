# 007 Evaluation splits and gates

Status accepted for Harbor V2. Date 29 November 2026.

## Context

V1 development scenarios were tuned together with the rule router.

## Decision

Freeze the historical evidence, run development regressions in CI, and support independently authored validation and sealed holdouts.

## Alternatives

A single success rate or a judge-only gate offers weaker evidence and conceals false routing.

## Consequences

Report applicable populations and intervals. Independent scores require an external author and a frozen implementation.
