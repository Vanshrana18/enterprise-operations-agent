# Threat Model

## Assets
- Enterprise incident and service data.
- Internal runbooks and documents.
- User identities and permissions.
- Integration credentials.
- Agent workflow state.
- Operational tools and execution capabilities.
- Approval and audit records.

## Trust boundaries
1. User and uploaded content -> application.
2. Retrieved documents -> model context.
3. Model output -> tool gateway.
4. Tool gateway -> external systems.
5. Approval interface -> execution service.
6. Tenant boundary -> shared storage and retrieval.

## Threats and mitigations
- **Direct/indirect prompt injection:** treat input and retrieved documents as untrusted; delimit content; never let text override policy.
- **Unauthorized tool use:** server-side RBAC/ABAC, tool allowlists and least privilege.
- **Model-generated dangerous arguments:** strict schemas, validation and policy checks.
- **Approval spoofing/replay:** bind approval to actor, exact action, arguments, expiry and one-time execution.
- **Duplicate execution:** idempotency keys and execution ledger.
- **Data leakage:** tenant-aware access checks, retrieval filters, redaction and secret isolation.
- **Tool compromise:** narrow tool permissions, timeouts, resource limits and isolated execution.
- **Hallucinated diagnosis:** evidence references, uncertainty and verification.
- **Workflow tampering:** durable state controls and append-only audit events.
- **Denial of service/cost abuse:** rate limits, token budgets, bounded loops and timeouts.

## Safety invariants
- Deny by default.
- The LLM cannot grant permissions.
- No free-form shell or SQL execution.
- No sensitive action without the required approval.
- Approval applies only to the reviewed action and arguments.
- Verification uses fresh observations.
- Failure or uncertainty is never reported as success.

## Initial STRIDE exercise
For each component, document spoofing, tampering, repudiation, information disclosure, denial of service and elevation of privilege. Revisit the model whenever new tools or integrations are added.
