# 010 Trusted traces and redacted diagnostics

Status accepted for Harbor V2. Date 29 November 2026.

## Context

Traces must explain both successful and failed requests without leaking payloads.

## Decision

Generate external ingress trace IDs, link external parents, and propagate internally only after workload verification.

## Alternatives

Accepting remote trace and correlation IDs would let untrusted clients control internal linkage.

## Consequences

Sampled traces record bounded status codes and safe exception types. Production still needs secure retention and access.
