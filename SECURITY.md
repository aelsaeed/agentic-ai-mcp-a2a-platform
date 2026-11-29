# Harbor security

Use the explicit loopback demo to inspect synthetic workflows. Use generated scoped credentials for standalone services and Compose. Treat generated files and provider credentials as private, and limit the public gateway to trusted local use until production TLS and identity controls are in place.

The quality workflow audits the lockfile and scans Git history for credentials. Security tests exercise secured TCP traffic, invalid and expired proofs, replay, request binding, role-scoped tools and ownership.

Report vulnerabilities privately to the repository owner. Once published, use GitHub private vulnerability reporting if enabled. Include the affected version, authorization boundary and expected/actual behavior. Use synthetic references and redact secrets.

[Threat model](docs/threat-model.md) · [Deployment](docs/deployment.md)
