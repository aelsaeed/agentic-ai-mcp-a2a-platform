# Inspect Harbor requests

Raise the secured stack with the telemetry overlay:

```sh
uv run --locked harbor keys
docker compose --env-file .flagship/identity/compose.env -f docker-compose.yml -f infrastructure/observability.compose.yml up -d --build --wait
uv run --locked python scripts/trace_demo.py
```

If credentials already exist, reuse them and begin with the Compose command. Use the emitted trace ID in [Jaeger](http://127.0.0.1:16686). The successful trace links the gateway, all three agents and MCP. Tool spans are children of MCP server spans. The failure trace demonstrates an agent task asking for an unavailable owned resource. The automated error test injects a branch exception and verifies the partial response, the span error status and its sanitized type.

The external request starts a fresh trace and correlation ID. Trusted internal calls carry parentage and the generated ID. Structured logs carry correlation, service, operation and safe error types. They omit prompt text, tool results and exception messages. Server warnings are redacted. Jaeger and Prometheus in the overlay are loopback services with transient local storage.

Useful Prometheus queries include:

```promql
up{job="flagship"}
sum by (skill, result) (increase(flagship_routing_total[5m]))
sum by (tool, result) (increase(flagship_tool_seconds_count[5m]))
sum(flagship_sqlite_seconds_sum) / sum(flagship_sqlite_seconds_count)
sum by (agent) (increase(flagship_retries_total[5m]))
sum by (layer) (increase(flagship_timeouts_total[5m]))
```

Telemetry stays local by default. Apply access controls, retention and sampling to production telemetry. Stop with the same Compose paths and the `down` command.

[Trace integration tests](../tests/integration/) · [Measured benchmark](benchmarking.md)
