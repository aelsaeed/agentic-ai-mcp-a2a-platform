# Repository instructions

Keep this an independent reference platform. Use public protocol docs, original code, and synthetic fixtures. Never copy employer implementations, prompts, datasets, credentials or internal documentation. Keep payment skills read-only.

- Put public contracts in `contracts.py`, deterministic routing policy in `policies.py`, and SDK calls in protocol adapters. Preserve TCP-level tests for both protocols.
- Resolve customer ownership from authenticated identities. Keep argument binding, role allowlists and storage predicates server-side. Treat user prompts and model output as untrusted inputs.
- Use Python 3.12 and the checked-in uv lockfile. Verify the official spec and stable SDK release before changing a binding or version.
- Use brief commits by concern. Update the golden dataset version for material changes to the evaluation contract. Publish only with the repository owner's approval.
- Keep secrets and request payloads out of logs, commits and evidence files. Use the local demo subjects in examples.

## Validate

```sh
uv sync --locked
uv run --locked ruff check
uv run --locked ruff format --check
uv run --locked mypy
uv run --locked pytest --cov=flagship --cov-report=json:.flagship/coverage.json
uv run --locked python scripts/check_core_coverage.py .flagship/coverage.json
uv run --locked flagship evaluate
```

Run the Compose and trace smoke tests after deployment or instrumentation changes. Follow the benchmark procedure in [Evaluation](docs/evaluation.md) before updating reported performance.
