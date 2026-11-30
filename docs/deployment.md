# Deploy Harbor

## Isolated native demo

```sh
uv sync --locked
uv run --locked harbor up --demo
```

Run `uv run --locked harbor demo --demo` in a second terminal. The supervisor starts five real HTTP listeners in one process on ports 8090–8094 and stops on Ctrl+C. Demo keys are generated in memory for that process. Separate service processes use secured credentials. Demo bindings accept loopback addresses only. `flagship` remains a compatibility alias for the `harbor` command.

## Secured Docker Compose

```sh
uv run --locked harbor keys
docker compose --env-file .flagship/identity/compose.env up -d --build --wait
uv run --locked harbor demo
docker compose --env-file .flagship/identity/compose.env down
```

On Unix, generate credentials as the non-root user running Compose. The generated env file passes that numeric UID/GID to the containers so they can read their own files. Credential files are created exclusively with owner permissions where supported. Windows uses inherited workspace ACLs. Keep the directory private. The key generator fails on an existing destination to protect active credentials. Generate a fresh directory and deliberately replace mounts when rotating.

The gateway listens on host loopback. Agents and MCP stay on the Compose network. Containers run as non-root with read-only roots and dropped capabilities. The gateway mounts only its credential document. Agent and MCP containers each receive their own document. The optional observability overlay mounts the metrics token separately for Prometheus. For a native secured supervisor, set `FLAGSHIP_CREDENTIALS` to the generated directory and run `harbor up`.

| Variable | Purpose |
| --- | --- |
| `FLAGSHIP_MODE` | `secured` by default. The `up --demo` switch selects isolated native demo mode. |
| `FLAGSHIP_CREDENTIALS` | Role-specific JSON file or directory containing each role's document. |
| `FLAGSHIP_*_URL` | Operator-controlled service origins used by Agent Cards and clients. |
| `FLAGSHIP_ROUTING` | JSON request budget, attempt and connection caps, retry count, base jitter, cleanup and admission settings. |
| `HARBOR_CUSTOMER_JWT_KEY_FILE` | Pinned public key for an external customer JWT issuer. Configure issuer, audience and algorithm with `HARBOR_CUSTOMER_JWT_ISSUER`, `HARBOR_CUSTOMER_JWT_AUDIENCE` and `HARBOR_CUSTOMER_JWT_ALGORITHM`. |
| `FLAGSHIP_CLIENT_TOKEN` | Explicit client bearer for the CLI. Without an override, secured Compose uses the generated client credential file. |
| `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` | Configured exporter URL ending in `/v1/traces`. |

TLS at the perimeter and in transit, identity-provider discovery and rotation, network policy and distributed replay caches belong to a remote deployment. Use a separate authorization scope and operational ingress before exposing real data. [Threat model](threat-model.md)

## Local model

Use an OpenAI-compatible `/v1/chat/completions` endpoint. The local development smoke used llama.cpp and the publicly available Qwen2.5-3B-Instruct Q4_K_M model. The model and its runtime are external dependencies with their own terms. The review used llama.cpp b12845, eight CPU threads and an 8,192-token context. Start an authorized local endpoint with the same alias.

```sh
llama-server -m path/to/qwen2.5-3b-instruct-q4_k_m.gguf --host 127.0.0.1 --port 11435 --alias harbor-local -t 8 -c 8192 -ngl 0
```

Run the smoke in a second terminal.

```sh
uv run --locked python scripts/provider_demo.py --url http://127.0.0.1:11435/v1 --model harbor-local
```

For an interactive PowerShell run:

```powershell
$env:FLAGSHIP_MODEL_MODE = 'openai'
$env:FLAGSHIP_MODEL_URL = 'http://127.0.0.1:11435/v1'
$env:FLAGSHIP_MODEL_NAME = 'harbor-local'
$env:FLAGSHIP_ROUTING = '{"default_timeout_ms":30000,"attempt_ms":26000,"retries":0,"cancel_ms":200}'
uv run --locked harbor up --demo
```

Use `export` in Bash. Set `FLAGSHIP_MODEL_FORMAT=json_object` for providers that support JSON mode without JSON Schema. JSON Schema mode is the default. The gateway and Accounts agent consume the configured endpoint. The gateway sends prompts to the provider and the Accounts workflow may additionally send authorized synthetic evidence. Use only approved providers and data. Configure `FLAGSHIP_MODEL_API_KEY` only for endpoints that require it. Model failures remain visible.

[Qwen model card](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF) · [llama.cpp release used for local smoke](https://github.com/ggml-org/llama.cpp/releases/tag/b12845)
