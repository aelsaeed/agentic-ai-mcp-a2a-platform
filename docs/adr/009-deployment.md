# 009 Secured deployment boundaries

Status accepted for Harbor V2. Date 29 November 2026.

## Context

A generic default must avoid exposing known demo credentials.

## Decision

Use an explicit loopback supervisor for demo and secured per-service credentials in Compose.

## Alternatives

A wide-open demo or shared secret across all services would be convenient but give broader trust.

## Consequences

Linux source mounts use the invoking UID. Production needs TLS, workload identity, traffic policies and durable task state.
