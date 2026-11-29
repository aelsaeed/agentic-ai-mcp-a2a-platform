# Threat model

## Scope and trust boundaries

The dataset represents two fictional customers. The gateway accepts a customer bearer and propagates the verified subject to a configured agent. Each agent can sign only its own route to MCP when issued the minimum secured-mode credentials. The MCP service has the verification keys for its three inbound links and serves an immutable synthetic store. Card directories, model servers and observability exporters are operator configuration.

| Threat | Implemented controls |
| --- | --- |
| Cross-customer reads and task access | Customer identity comes from the verified bearer. SQLite predicates require that identity. The A2A task store scopes get, list and cancel to the authenticated owner. Unknown and foreign records share one result. |
| Confused deputy and tool misuse | Distinct link keys and signed audience, caller, customer and deadline. Fixed skill-to-tool mapping, role-scoped listing and invocation, closed input schemas and parameterized reads. |
| Credential disclosure through discovery | A2A card endpoint must match the configured origin and path. The discovery request carries trace headers and no bearer. HTTP redirects are disabled for the A2A client. |
| Prompt injection and unsupported writes | Deterministic checks handle known suspicious patterns and unsupported actions before model inference. Model output is a bounded list of allowed labels. The server derives arguments from the request and the SQLite connection permits reads. |
| Oversized inputs and resource use | Bounded request bodies, model response size, concurrency, time budgets, retries and terminal task retention. |
| Payload leakage | Application audit events report fixed operations and outcomes, with trace and correlation IDs. Default service commands disable raw access logging and discard SDK log output. |
| Dependency and secret exposure | uv lockfile, dependency audit, digest-pinned demo images and Git history scanning. |

## Residual risks and deployment controls

- The pattern guard is language-specific and bypassable. Access control and read-only tools remain the primary safety boundaries. An allowed model label can still express the wrong intent.
- Demo credentials and deterministic signing keys are public. Secured mode still uses symmetric, replayable credentials within the request expiry window. A compromised service can impersonate callers on its trusted links. Deploy real customer authentication, workload identity, mTLS, key rotation and an authorization policy per operation.
- Use network perimeter controls and a gateway rate limiter. Configure the trusted host and TLS termination deliberately. Restrict health, metrics, telemetry exporters and origin URLs to operator-managed networks.
- Cloud model endpoints receive the prompt in OpenAI-compatible mode. Use approved data handling, routing, residency, retention and egress controls before using real data.
- Task history and logs need retention, access control and operational governance. Enforce a retention schedule, redaction policy and trace sampling policy before deployment.
- Evaluate malicious and multilingual prompts, the exact deployed policy, model versions and dependency advisories continuously. Treat the local suite as measured evidence for its fixture.

[Security policy](../SECURITY.md)
