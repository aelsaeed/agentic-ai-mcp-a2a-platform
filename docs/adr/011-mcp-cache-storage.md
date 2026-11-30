# 011 Scoped discovery and serialized SQLite

Status accepted for Harbor V2. Date 29 November 2026.

## Context

The MCP helper rediscovered catalogs, and a load test exposed concurrent cursor errors after offloading reads.

## Decision

Use typed SDK calls and one catalog cache per agent role. The server filters `tools/list` by the calling role and authorizes every call, so the catalog does not vary by customer and a stale entry cannot widen access. Discovery holds no lock across the network call. Concurrent cold callers list with their own proofs and deadlines. The first successful discovery publishes a catalog. Late responses cannot replace a newer catalog, and failed listings leave the cache alone. A structured tool-unavailable response invalidates only the catalog the caller used. Record misses never invalidate it. Serialize the shared connection's execution and fetch in worker threads.

Amended 30 November 2026. The first V2 cache was keyed per customer behind one global lock, which serialized discovery across customers.

## Alternatives

Keeping all reads on the event loop would avoid thread interactions but block protocol processing. Separate connections or a server DB would help larger workloads.

## Consequences

One warm call requires one HTTP request. The shared cursor boundary remains a deliberate serialized stage.
