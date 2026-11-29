# Contributing

Install uv and run `uv sync --locked`. Use `uv run --locked harbor up --demo` to work with the five loopback service boundaries locally. Tests create isolated loopback listeners with ephemeral ports.

Use the [validation commands](AGENTS.md#validate) before proposing a change. Include a wire regression for protocol or authorization changes. Add concise ADRs for changes to component responsibilities or trust boundaries.

For development evaluation changes, include a specific expected skill, tool, fixture fact or failure reason. Keep externally authored held-out prompts outside the checkout. Keep expected values independent of the implementation's output. Reports should identify the dataset, model mode and runtime. Use a new version for incompatible changes and retain an earlier fixture or report if it helps explain the change.

Use the local demo customer tokens only with the seeded platform. Follow [Security](SECURITY.md) for reporting vulnerabilities.
