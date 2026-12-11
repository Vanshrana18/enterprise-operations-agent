# Definition of Done

A feature is done only when:

## Product
- User story and acceptance criteria are satisfied.
- Failure and permission-denied paths are handled.
- User-visible status is accurate.

## Engineering
- Code is typed, reviewed and modular.
- Unit/integration tests pass.
- Errors are handled and logged.
- Database changes have migrations.
- Configuration and secrets are externalized.
- No credentials or personal data are accidentally logged.

## AI
- Inputs and outputs use explicit schemas.
- Tool calls are validated and authorized.
- Retrieval sources are traceable.
- Uncertainty and missing evidence are represented.
- Evaluation cases are added.
- Token/latency/resource usage is measured where relevant.

## Security
- Least privilege is applied.
- Dangerous actions are allowlisted and policy-checked.
- Required approvals are enforced server-side.
- Audit records are generated.
- Prompt-injection and misuse tests are considered.

## Documentation
- README and relevant design docs are updated.
- API/tool contracts reflect actual behavior.
- Known limitations are documented.
- Feature status is not overstated.
