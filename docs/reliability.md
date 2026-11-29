# Reliability

The gateway starts the request clock when it accepts a validated REST body. Ingress separately limits body size to 16 KB and read time to three seconds. The default request budget is 3.5 seconds and can be set per request within 150 ms to 15 seconds. The gateway reserves 100 ms by default for best-effort A2A cancellation, caps each attempt at 1.1 seconds and passes the signed absolute deadline downstream. Hosts must agree on wall time.

The gateway retries connection failures and HTTP 502, 503 and 504 before an A2A task is observed. There is one retry by default with exponential backoff and full jitter. The configured cap permits at most two retries. SDK task errors, business rejections and already accepted tasks are not redispatched automatically. The gateway limits connection setup to 250 ms. Domain agents and MCP do not add retry layers.

An accepted A2A task is eligible for a bounded `CancelTask` request when its stream times out, is invalid or the REST client disconnects. The agent's signed deadline is the backstop if cancellation is unconfirmed. Closing an MCP SDK session cancels the client wait. The MCP server enforces the same signed deadline on its read and does not start expensive work. In-flight reads can finish before a remote cancel is seen.

An unavailable skill retains its error, attempt count and task ID when known. The gateway returns successful items alongside failed ones. Parallel results use planned order. A non-retryable business error can be indistinguishable from an absent record by design.

Each gateway bounds admitted requests and per-request fan-out. Agents and MCP bound request admission and agent execution slots. An agent retains up to 256 terminal tasks per synthetic customer for up to 15 minutes, pruned on access. Local process shutdown drains listeners, closes HTTP pools and flushes telemetry within configured shutdown limits. Restart loses process-local task state.

`/healthz` reports liveness. MCP readiness probes the fixture. Agent readiness depends on MCP readiness, and gateway readiness checks enabled agents. Model availability is assessed per request. Fault injection is disabled by default and gated to local demo settings. The golden evaluation runs missing-agent, retry-once, MCP unavailability and deadline scenarios without external services.
