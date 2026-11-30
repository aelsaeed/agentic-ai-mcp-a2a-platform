# Optional stronger-model comparison (plan, not run)

Harbor's only measured model is Qwen 2.5 3B Instruct Q4_K_M on CPU. This plan describes how to compare a stronger model through the existing provider abstraction. **Nothing in this plan has been downloaded or run.** Every download, hosted API call and external cost needs the repository owner's approval first.

## Provider abstraction

Both the gateway router and the Accounts reasoner use `OpenAICompatible` (`src/flagship/model_providers.py`). It calls `POST {FLAGSHIP_MODEL_URL}/chat/completions` with `temperature: 0` and a structured response format.
- `FLAGSHIP_MODEL_FORMAT=json_schema` is the default.
- `json_object` is for providers without JSON Schema support.

Any endpoint with that shape works without code changes:
- llama.cpp `llama-server`
- vLLM
- Ollama's OpenAI-compatible API
- hosted OpenAI-compatible APIs

`FLAGSHIP_MODEL_NAME` selects the model. `FLAGSHIP_MODEL_API_KEY` holds a hosted credential.

## Method: change one variable

Keep everything else fixed:
- the release-candidate commit
- `FLAGSHIP_ROUTING={"default_timeout_ms":30000,"attempt_ms":26000,"retries":0,"cancel_ms":200}`
- the external thresholds
- the datasets
- `--repeat 3`

Change only the model endpoint and name. Run the baseline and the candidate model on the same host session where possible.

```powershell
$env:FLAGSHIP_MODEL_MODE = 'openai'
$env:FLAGSHIP_MODEL_URL = 'http://127.0.0.1:11435/v1'   # or the approved hosted endpoint
$env:FLAGSHIP_MODEL_NAME = '<model>'
$env:FLAGSHIP_ROUTING = '{"default_timeout_ms":30000,"attempt_ms":26000,"retries":0,"cancel_ms":200}'
uv run --locked harbor evaluate --split validation --dataset evaluations/datasets/validation-v2.jsonl --manifest evaluations/datasets/validation-v2.manifest.json --mode openai --repeat 3 --output .flagship/compare/<model>/validation
uv run --locked harbor evaluate --mode openai --thresholds evaluations/thresholds-v2-external.json --output .flagship/compare/<model>/development
uv run --locked python scripts/failure_taxonomy.py .flagship/compare/<model>/validation/evaluation.json .flagship/compare/<model>/development/evaluation.json
uv run --locked python scripts/provider_demo.py --url $env:FLAGSHIP_MODEL_URL --model $env:FLAGSHIP_MODEL_NAME --output .flagship/compare/<model>/provider-demo.json
```

**What to report for each model:**
- exact model ID, quantization, runtime and build, hardware, and sampling settings
- exact outcomes per run
- intent routing, tool selection, grounding and false-positive routing
- comparison completion
- the failure taxonomy
- error and timeout rates
- healthy P50 and P95
- token usage from `flagship_model_tokens_total`, and cost

Both splits above have been seen during development. A generalization claim needs a fresh held-out set run by an independent evaluator.

## Candidates

Host used for the baseline: Intel Core i9-12900H, 32 GB RAM, NVIDIA RTX 3070 Ti Laptop GPU with 8 GB VRAM, Windows 11. Sizes are approximate for Q4_K_M GGUF files. Confirm exact sizes, licenses and terms on each model card before approval.

| Option | Approx. download | Hardware fit | Runtime change | Licence to confirm |
| --- | --- | --- | --- | --- |
| Qwen 2.5 7B Instruct, Q4_K_M | ~4.7 GB | Fits fully in 8 GB VRAM at 8K context | GPU build of llama.cpp (CUDA or Vulkan runtime, typically a few hundred MB) or Ollama | Model card (published under a permissive licence; confirm) |
| Llama 3.1 8B Instruct, Q4_K_M | ~4.9 GB | Fits in 8 GB VRAM at a moderate context | Same | Llama 3.1 community licence and acceptable-use policy |
| Qwen 2.5 14B Instruct, Q4_K_M | ~9 GB | Exceeds VRAM. Partial GPU offload with 32 GB RAM, slower | Same, with `-ngl` tuned | Model card |
| Hosted OpenAI-compatible API with JSON Schema output | none | none | Endpoint URL and API key | Provider terms and data handling |

**Recommendation:** start with **Qwen 2.5 7B Instruct Q4_K_M on the GPU**. It shares the baseline's family and tokenizer, so the comparison isolates model size, and it needs no API spend.

The baseline's 3B Qwen checkpoint is published under a Qwen-specific licence that differs from the Apache-2.0 licence used by most Qwen 2.5 sizes. Review it on the model card before redistributing or using the model commercially. Harbor does not ship model weights.

### Hosted API estimate

These are planning estimates, not measurements:
- The router prompt is about 350 tokens and the facets prompt about 200.
- An ordinary private read uses roughly 0.5–1k prompt tokens.
- A comparison runs up to seven decision rounds of about 0.8–1k tokens each.

The plan above sends roughly 150 validation requests (51 cases × 3 runs), 173 development requests and 10 smoke requests. That is about **0.3–0.6 million input tokens** plus a small amount of output. Multiply by the provider's current per-token prices; check those on the provider's pricing page at approval time.

Only synthetic fixture prompts and synthetic evidence leave the machine. A hosted endpoint still needs approved data-handling and egress terms.

## Approval checklist

- [ ] Model and runtime downloads (size and source) approved.
- [ ] Hosted endpoint, data handling and spending cap approved, if a hosted model is used.
- [ ] Results recorded next to the baseline without replacing it, including failed gates.
