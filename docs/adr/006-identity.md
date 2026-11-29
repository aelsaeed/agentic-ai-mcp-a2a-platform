# 006 Customer identity and workload proofs

Status accepted for Harbor V2. Date 29 November 2026.

## Context

Public demo-derived credentials and replayable symmetric tokens weakened the original topology.

## Decision

Require secured service config by default. Use opaque subjects and per-link, one-use Ed25519 proofs bound to HTTP requests.

## Alternatives

Shared HMAC keys shift lower complexity into broader trust. Managed workload identity and mTLS fit a production deployment.

## Consequences

Replay protection is process-local. Generate files for local services and use managed rotation and distributed replay controls for replicas.
