# 011 Scoped discovery and serialized SQLite

Status accepted for Harbor V2. Date 29 November 2026.

## Context

The MCP helper rediscovered catalogs, and a load test exposed concurrent cursor errors after offloading reads.

## Decision

Use typed SDK calls and subject-scoped catalog caching. Serialize the shared connection's execution and fetch in worker threads.

## Alternatives

Keeping all reads on the event loop would avoid thread interactions but block protocol processing. Separate connections or a server DB would help larger workloads.

## Consequences

One warm call requires one HTTP request. The shared cursor boundary remains a deliberate serialized stage.
