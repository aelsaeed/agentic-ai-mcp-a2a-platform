# Harbor V2 remediation tracker

Baseline `8f3767c`. The independent review's reported score was 5.4/10. Its 16 paraphrases and baseline protocol probes came from the supplied audit. This branch records engineering evidence separately from reviewer observations.

| ID | Baseline verification | Status and planned evidence |
| --- | --- | --- |
| H1 | Co-authored 151-case corpus, fixed 100% gates and independent 16-prompt probe located | Open. Freeze historical evidence and add split-aware evaluation. |
| H2 | Raw synchronous and streaming text rejected inside SDK because no Task was enqueued | Implemented. Raw text contract covers terminal success, rejection and task continuation. |
| H3 | Hard-coded 1.5 s HTTP client setting and failing SDK timeout-classification regression | Implemented. Wire checks cover a two-second slow agent against different settings. |
| H4 | Demo is the configuration default and non-loopback serve permits it | Open. Require secured configuration for network deployments. |
| M1 | An injected exception raises an ExceptionGroup and loses the sibling result | Implemented. Regression preserves partial output and cancellation. |
| M2 | Spans suppress exception recording and no application error statuses are set | In progress. Add sanitized events and verify successful and failed traces. |
| M3 | Named-subject matches and negation-unaware parsing | Open. Treat interpretation and authorization as separate decisions. |
| M4 | 100 ms cleanup taken from a 150 ms request and inconsistent settings accepted | Implemented. Bound cleanup to part of a short request and validate schedule. |
| M5 | Missing records and forbidden tools use distinct MCP result shapes | Open. Use standard tool errors and annotations. |
| M6 | Fixture literals define subject type and secured token-map keys | Open. Introduce opaque identity. |
| M7 | Demo HMAC proofs are reusable and verification holds signing material | Open. Bind one-use asymmetric credentials to individual HTTP requests. |
| M8 | Evaluation, benchmark and CLI omitted from coverage gate | Open. Test failure cases and add meaningful gates. |
| M9 | Adversarial keyword matches score as authorization, false positives omitted | Open. Recompute metrics using eligible populations. |
| M10 | One timing observation per load cell with no resource sample | Open. Repeat cells and capture spread and per-service usage. |
| M11 | Deterministic adapter on every domain and repeated MCP listings | Open. Build bounded reasoning and cache scoped descriptions. |
| L1 | Ingress adopts supplied trace and correlation headers | Open. Re-root public traces. |
| L2 | Gateway operational endpoints open by default | Open. Restrict them under secured mode. |
| L3 | Retry jitter uses pre-attempt elapsed budget | Implemented. Recalculate before sleep and again before the attempt. |
| L4 | SQLite runs synchronously on the service event loop | Open. Profile and offload if appropriate. |
| L5 | Product and package naming need consistent documentation | Open. |
| L6 | Single ADR decision table | Open. Record individual changes. |
| L7 | Hosted Actions unavailable for a local-only branch | Accepted residual risk. Run CI-equivalent checks locally. |
| L8 | Skills lack descriptions and examples beyond headings | Implemented. Card includes action scope and representative examples. |
