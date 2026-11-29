# Protocol interoperability

| Protocol | Binding and implementation |
| --- | --- |
| A2A 1.0 | JSON-RPC over HTTP with SSE events. Official `a2a-sdk[http-server]` 1.3.1 constructs the card, server routes, task handler, exchange and cancellation. |
| MCP 2026-07-28 | Streamable HTTP via official `mcp` 2.3.0. The server uses stateless HTTP and JSON responses. Agents open SDK sessions and use discovery, tool listing and tool invocation. |

Official references checked on 29 November 2026. [A2A specification](https://a2a-protocol.org/v1.0.0/specification/) · [A2A SDK release](https://github.com/a2aproject/a2a-python/releases/tag/v1.3.1) · [MCP specification](https://modelcontextprotocol.io/specification/2026-07-28) · [MCP SDK release](https://github.com/modelcontextprotocol/python-sdk/releases/tag/v2.3.0)

## A2A client contract

Each agent serves a public card at `/.well-known/agent-card.json` and JSON-RPC at `/a2a`. The gateway verifies the interface version, binding, expected endpoint and streaming capability before sending signed credentials. Read-only skills are advertised on each card.

Send one structured data part conforming to the `Work` model and use `A2A-Version: 1.0` with a signed gateway-to-agent bearer. The skill selects the domain operation. The client can use `SendMessage` or stream the task with `SendStreamingMessage`. A normal stream carries the submitted task, working update, outcome artifact and terminal update. The task owner can call `GetTask`, `ListTasks` and `CancelTask`. The service uses the authenticated subject for ownership. The SDK's tenant field grants no authority over another subject.

The agents share a protocol runtime and deploy independently. They implement a common application-specific data-part contract. The endpoint assumes the reference link credential in demo and secured modes, so generic A2A clients need that credential and a valid work data part. The reference tests cover JSON-RPC 1.0. Other bindings and earlier revisions have no compatibility claim.

## MCP client contract

Agents pin the modern protocol version and call `tools/list` and `tools/call` at `/mcp`. The contract test also probes `server/discover` with SDK negotiation. A short-lived role- and subject-scoped link bearer accompanies each HTTP request. Role visibility filters the tool listing and invocation rechecks access. Input schemas are closed to extra fields. MCP execution errors carry a fixed code. A missing or foreign business resource returns the same `not_available` result. The consumer validates structured content again before it creates an A2A artifact.

[Contract tests](../tests/contract/) verify real wire interoperability over TCP. [Security tests](../tests/security/) exercise invalid credentials, disallowed tools, invalid arguments and customer isolation.
