# 008 Offline execution

Status accepted for Harbor V2. Date 29 November 2026.

## Context

Many reviewers need to reproduce the full stack without acquiring model credentials.

## Decision

Use deterministic offline policies through actual listeners, official protocol SDKs and synthetic SQLite.

## Alternatives

Replacing wire hops with fakes would shorten tests while missing real protocol and lifecycle behavior.

## Consequences

Offline benchmarks measure orchestration and storage. Provider execution uses separate observations and release gates.
