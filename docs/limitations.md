# Limitations and production roadmap

## Current scope

- The fictional fixtures cover two subjects, USD-only balances and a small catalog. The service performs no state-changing financial operations.
- The rule-based classifier targets English examples in the supported domains. Broader language, ambiguity and prompt-injection coverage need independent evaluation.
- The OpenAI-compatible provider has contract tests for valid and malformed responses. The release run uses deterministic inference. Record separate quality and latency measurements for any deployed model.
- A2A tasks and the seeded SQLite store are process-local. Task state is lost on restart. Jaeger and Prometheus provide local operational evidence with transient storage.
- The examples use static credentials and local networking. The Compose profile intentionally favors ease of inspection.
- Benchmark results come from one workstation with a Windows client and Linux containers. Capacity depends on runtime resources, worker topology and the inference endpoint.
- A2A version 1.0 JSON-RPC and modern MCP Streamable HTTP have wire coverage. Testing an independent SDK implementation or additional bindings would strengthen portability.

## Production changes

1. Integrate customer authentication, workload identities and mTLS. Use managed secret rotation, explicit authorization policy and request-level quotas. Subject deployment to a security review.
2. Move owned A2A task state, versioned events and cancellation to a shared store or message broker with expiry, idempotency and cross-replica coordination. Validate resubscription and failover under load.
3. Replace the fixture with governed read models. Add audit access controls, data classification, lineage, retention and deletion policy, tenant onboarding and operational monitoring.
4. Define availability and latency objectives for each dependency. Add autoscaling policies, failure drills, resource limits, canary release gates and a tested rollback plan.
5. Define recovery time and recovery point objectives. Test encrypted backup, point-in-time restore and service-level recovery in a separate environment.
6. Evaluate multilingual queries and realistic adversarial prompts using a reviewed dataset. Keep deterministic, real-model and production shadow results separately scoped.
