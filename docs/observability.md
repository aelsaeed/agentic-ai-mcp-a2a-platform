# Observability

```sh
docker compose -f docker-compose.yml -f infrastructure/observability.compose.yml up -d --build --wait
uv run --locked python scripts/trace_demo.py
```

The script asks the gateway for balance, payment status and card replacement guidance. It takes the trace ID from the response, polls Jaeger until spans arrive from all five services, verifies all three MCP tool parent links and checks the Prometheus target status. It writes `.flagship/trace-demo.json`. The checked-in [trace evidence](../evaluations/reports/trace-demo.json) captures an observed end-to-end request.

Open [Jaeger](http://127.0.0.1:16686) and search the latest trace by its ID. Expand `gateway.ask` and the three `a2a.delegate` spans. Each delegation has an agent `a2a.rpc` span, `agent.execute`, `mcp.client` and one or more server `mcp.rpc` spans. Tool spans show the selected reads. Jaeger uses transient memory storage in this stack.

Use the response's correlation ID to filter `docker compose logs --no-log-prefix`. PowerShell users can pipe the logs to `Select-String -SimpleMatch $correlationId`. Bash users can pipe to `grep -F "$correlation_id"`. Structured audit logs contain trace ID, correlation ID, service, bounded outcome and duration fields. Filtering works across the gateway, A2A and MCP logs.

## Prometheus queries

Open [Prometheus](http://127.0.0.1:9090) after generating demo traffic.

```promql
up{job="flagship"}
histogram_quantile(0.95, sum by (le) (rate(flagship_request_seconds_bucket{operation="gateway.ask"}[5m])))
sum by (skill, result) (increase(flagship_routing_total[5m]))
sum by (tool, result) (increase(flagship_tool_seconds_count[5m]))
sum by (agent) (increase(flagship_retries_total[5m]))
sum by (layer) (increase(flagship_timeouts_total[5m]))
```

Use `flagship_model_tokens_total` when the compatible inference endpoint returns usage. The evaluation CLI writes `evaluation.prom` for Prometheus textfile ingestion by an operator-managed collector.

Shut down with `docker compose -f docker-compose.yml -f infrastructure/observability.compose.yml down`.
