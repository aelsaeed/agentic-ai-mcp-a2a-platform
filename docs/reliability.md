# Harbor reliability

The request clock starts after receipt of a validated REST body. Ingress separately caps request bodies at 16 KB and read duration at three seconds. Request budgets range from 150 ms to 30 seconds. The default budget is 3.5 seconds. An attempt, its eligible retries, worst-case backoff and cleanup must fit the configured default, and the explicit connection cap must fit an attempt.

The gateway reserves at most one third of a caller's shorter deadline for cancellation, subject to the configured maximum. In-process timing uses a monotonic clock. Signed downstream absolute deadlines require synchronized wall clocks. The request and per-attempt budget contexts control response timing. The HTTP client has a configurable connection cap and no additional read deadline.

Retry only eligible pre-acceptance connection failures and HTTP 502/503/504. An observed task is never automatically redispatched. Recoverable retries use exponential jitter and recalculate time both before sleeping and before dispatch. SDK timeouts and task deadline outcomes use the deadline error code.

A `CancelTask` request is best effort and fitted inside the remaining cleanup window. Stream disconnection cancels the gateway branch, and downstream deadlines bound work when cancel is unconfirmed. Domain and MCP calls use the same signed overall deadline. SQLite work runs in a worker thread. A brief read already started may finish after cancellation.

Each gateway branch handles ordinary exceptions and emits a sanitized trace and log event. Successful siblings remain in planned result order. Task cancellation and system-level exceptions propagate. Admission, fan-out and model decisions are bounded. The SDK releases idle execution state after 60 seconds. Per-customer inactive task history retains up to 256 interrupted or terminal tasks for up to 15 minutes, with pruning on access.

[Failure regressions](../tests/e2e/) · [Replay and identity](threat-model.md)
