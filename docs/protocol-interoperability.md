# Protocol interoperability

Harbor uses **A2A 1.0** with official Python SDK 1.3.1 and **MCP 2026-07-28** with official Python SDK 2.3.0. [A2A specification](https://a2a-protocol.org/v1.0.0/specification/) · [A2A SDK](https://github.com/a2aproject/a2a-python/releases/tag/v1.3.1) · [MCP tools specification](https://modelcontextprotocol.io/specification/2026-07-28/server/tools) · [MCP SDK](https://github.com/modelcontextprotocol/python-sdk/releases/tag/v2.3.0)

## A2A JSON-RPC and SSE

Find the Agent Card at `/.well-known/agent-card.json` and send standard JSON-RPC to `/a2a` with an operator-authorized workload proof. The public card advertises text and JSON input modes and provides examples. Its security scheme identifies a Harbor Ed25519 workload JWT and describes request binding. A generic client needs operator-provisioned signing credentials and a signer. See the secured-wire fixture for a raw JSON-RPC example. `SendMessage` supports synchronous responses. `SendStreamingMessage` publishes the initial task, working status, artifact and terminal status. Invalid or unsupported messages create a task first and end in `REJECTED`. Generic clients can send plain text without Harbor's internal `Work` packet.

For a missing payment ID, the task returns `INPUT_REQUIRED`. Send a follow-up text message with both its task ID and context ID to resume with the same authenticated customer. Polling and cancellation require fresh, request-bound proofs. A2A owner checks use identity derived from the verified credential. The standalone fixtures exercise synchronous, streaming, clarification and cancellation against live listeners.

Current scope covers the JSON-RPC binding and the demonstrated work states. Push notifications, shared task recovery and other bindings remain outside the compatibility claim. [Raw JSON-RPC wire fixtures](../tests/contract/test_generic_client.py) · [Task lifecycle](../tests/contract/test_task_lifecycle.py)

## MCP Streamable HTTP

MCP clients pin 2026-07-28 and use SDK request types and Streamable HTTP. A test also exercises SDK protocol discovery. Each agent instance caches its role's tool schemas for 30 seconds. Results, customer identifiers and credentials stay out of the catalog. Concurrent cold callers can list in parallel under their own deadlines. Failed discovery never populates the cache. Lease expiry or a structured tool-unavailable response refreshes discovery. Ordinary record misses keep the catalog warm. Every tool invocation still rechecks role and owner at the server. The client uses the SDK's typed request path and validates the structured result with a known Pydantic contract, avoiding SDK helper rediscovery on a new stateless session.

Tools advertise read-only, idempotent, closed-world hints. Failures such as missing resources, invalid arguments and disallowed tools use `isError: true` with a typed code. Foreign and absent records share the same error. Successful results carry a concrete output schema. The streamable HTTP binding covers requests and result transport. Tool subscriptions, server-driven inputs, destructive tools and legacy bindings are outside Harbor's supported workflow.
