# Harbor threat model

## Trust boundaries

Customer credentials authenticate at the gateway. Static fixture credentials are hashed at rest. An optional adapter verifies a customer JWT against a pinned issuer, audience, algorithm and public key. Both adapters produce opaque subjects. No prompt, model response, A2A tenant field or tool argument chooses that subject.

Each workload link uses Ed25519 through the standard cryptography and JWT libraries. The caller's credential file contains its outgoing private keys. The receiver holds the corresponding public keys. A proof includes issuer, audience, subject, deadline, issue time, expiry, nonce, and a binding to method, path and the exact request body digest. Each proof is valid for at most five seconds and is consumed on its first valid use. Task streaming authenticates when it opens. Polls, retries, MCP calls and cancellation each use a fresh proof.

Demo runs explicitly on loopback with ephemeral process-local keys. The default deployment requires generated credentials. The secured gateway and internal services require a separate credential for metrics and runtime configuration. Minimal liveness and readiness responses and Agent Cards remain available for health checks and discovery. Keep them on operator-controlled interfaces in deployment.

| Threat | Control |
| --- | --- |
| Cross-subject record access | SQL ownership predicates apply to each private query. Unknown and unowned records return the same response. |
| Cross-subject task access | SDK task get, list and cancel consult the verified owner. |
| Confused-deputy and replay | Per-link asymmetric keys, audience binding, request body binding, short TTL and bounded replay cache. |
| Prompt and tool-result injection | The model proposes only validated actions within discovered and locally permitted tool sets. Trusted code binds identity, references and budgets, validates citations, and renders facts. All tools use read-only data. |
| Credential forwarding | Card endpoints are pinned to configured origins and the gateway disables redirects. |
| Trace spoofing and disclosure | Ingress starts its own trace and correlation ID. An external parent can appear only as a link. Internal parent propagation requires a verified workload hop. App logs use registered codes and sanitized exception types. |
| Resource exhaustion | Request size and duration caps, bounded admission and task state, retry budget, replay capacity, model outputs and tool limits. |

## Remaining risks

- Each verifier accepts at most 8,192 live nonces. At capacity it rejects new proofs until expired entries are pruned on a later request. This preserves replay protection at the cost of availability during saturation. Replay state is local to a service process. Multiple replicas need coordinated replay state or verifiable channel binding. A restart can erase live nonce history within the short TTL. Local bearer transport requires a trusted network. Use TLS/mTLS in deployed environments.
- Workload files are local development material. Production requires managed key storage, identity federation, audit, rotation and revocation. The external customer JWT example uses a pinned key. It leaves discovery, key rotation and enterprise authorization policy to operators.
- A compromised authorized gateway can impersonate its subjects. A compromised agent can present proofs for its allowed downstream role. Database ownership and tool scopes still apply at MCP. Restrict trace, metrics and control-plane access.
- Language interpretation and heuristic injection detection can be incorrect. They are separate from authorization and tool execution. The model may ask for clarification or fail a semantically valid task.
- The reference uses in-memory synthetic SQLite and local task retention. Production data needs classification, retention, audit review, protection at rest and tested restore.

[Security policy](../SECURITY.md) · [Secured deployment](deployment.md)
