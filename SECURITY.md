# Security

Harbor is a synthetic-data reference platform. Run demo mode on a trusted workstation. The bundled customer credentials and signing keys are public fixtures. Secured mode requires distinct link keys and customer tokens from the environment. See the [threat model](docs/threat-model.md) for the boundaries and deployment requirements.

Report vulnerabilities privately to the repository owner. After publication, use GitHub's private vulnerability reporting if the repository enables it. Include the affected version and behavior, expected authorization boundary and impact. Use synthetic data in all reports and omit credentials.

The quality workflow scans pinned Python dependencies with pip-audit and Git history with Gitleaks. Security regressions exercise both wire protocols and customer authorization.
