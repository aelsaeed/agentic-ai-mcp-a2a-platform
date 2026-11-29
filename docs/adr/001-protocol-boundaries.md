# 001 A2A and MCP boundaries

Status accepted for Harbor V2. Date 29 November 2026.

## Context

Harbor delegates domain work and invokes narrow data operations.

## Decision

Keep A2A 1.0 JSON-RPC and SSE for tasks. Keep MCP 2026-07-28 Streamable HTTP for scoped tools.

## Alternatives

A single internal RPC would reduce dependencies but would remove independent discovery and task contracts.

## Consequences

Versioned TCP fixtures verify the boundaries. Extra bindings and push remain future work.
