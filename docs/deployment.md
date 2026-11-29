# Deployment

## Local development

Python 3.12, uv and Git are sufficient. uv installs the pinned Python dependencies. After the first install, the offline stack has no model, API or cloud dependency.

```sh
uv sync --locked
uv run --locked flagship up
```

Open another terminal in the checkout.

```sh
uv run --locked flagship demo
uv run --locked flagship demo --prompt "Show my spending and payment limits"
uv run --locked pytest
uv run --locked flagship evaluate
uv run --locked flagship benchmark
```

These commands work in Bash or PowerShell. Press Ctrl+C in the supervisor terminal to stop. For an individual service, use `uv run --locked flagship serve accounts` and set its origin and downstream environment variables as needed. Default loopback ports are 8090 for the gateway, 8091–8093 for agents and 8094 for MCP.

## Containers

```sh
docker compose up -d --build --wait
uv run --locked flagship demo
docker compose down
```

Each service runs as a separate process and container from the same locked image. The containers run as a numeric non-root user, drop capabilities and use a read-only root filesystem. Compose publishes the gateway to loopback and registers internal service DNS origins. Optional telemetry is enabled with the overlay in [Observability](observability.md).

## Runtime configuration

| Variable | Purpose |
| --- | --- |
| `FLAGSHIP_{GATEWAY,ACCOUNTS,PAYMENTS,SUPPORT,MCP}_URL` | Operator-controlled base origins. Match agent and MCP inbound Host headers to their configured origins. |
| `FLAGSHIP_ROUTING` | JSON object for `enabled_domains`, `max_skills`, `default_timeout_ms`, `attempt_ms`, `cancel_ms`, `retries`, `concurrency` and `parallel`. |
| `FLAGSHIP_MODEL_MODE` | `offline` by default or `openai` for the compatible adapter. |
| `FLAGSHIP_MODEL_URL`, `FLAGSHIP_MODEL_NAME`, `FLAGSHIP_MODEL_API_KEY` | Base endpoint ending in `/v1`, model name and optional credential. Configure the gateway only. |
| `FLAGSHIP_MODE` | Set `secured` to require environment credentials. The provided Compose file is a demo topology. |
| `FLAGSHIP_CUSTOMER_TOKENS` | Gateway-only JSON object mapping `demo-alex` and `demo-jamie` to distinct customer bearer strings. |
| `FLAGSHIP_KEY_<CALLER>_<TARGET>` | A distinct secret of at least 32 bytes on both sides of each trusted link. |
| `FLAGSHIP_CLIENT_TOKEN` | Override the synthetic demo customer bearer in the CLI. |
| `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` | Optional full endpoint, including `/v1/traces`. |

For secured mode, issue the three `GATEWAY_<DOMAIN>` link keys and the three `<DOMAIN>_MCP` keys. Scope each secret to its gateway/agent/MCP endpoints. The gateway also needs the customer credential mapping. Inject these through the deployment secret mechanism. Configure TLS and the identity perimeter before any remote exposure. Read the [threat model](threat-model.md) for remaining controls.

## Optional model

The adapter expects the OpenAI-compatible `POST /v1/chat/completions` response shape. Configure a local Ollama or vLLM endpoint that supports this shape and can return a JSON intent object. The gateway sends the prompt to the configured endpoint and returns a visible model error for unsuccessful or invalid responses.

PowerShell example for a local inference endpoint with an already downloaded model.

```powershell
$env:FLAGSHIP_MODEL_MODE = 'openai'
$env:FLAGSHIP_MODEL_URL = 'http://127.0.0.1:11434/v1'
$env:FLAGSHIP_MODEL_NAME = '<installed-model>'
uv run --locked flagship up
```

In Bash, use `export FLAGSHIP_MODEL_MODE=openai` and the corresponding `export` commands for the URL and model name. To test with a remote provider, configure the API key through the shell or secret store. Real inference is optional and may incur provider costs.
