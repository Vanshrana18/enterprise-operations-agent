# Requirements and Acceptance Criteria

## MVP functional requirements
- FR-01 Incident intake: user can submit a description and select/identify an affected service.
- FR-02 Identity: every request is associated with an authenticated actor.
- FR-03 Authorization: actor permissions are checked server-side.
- FR-04 Knowledge retrieval: relevant runbook chunks are returned with source identifiers.
- FR-05 Diagnostics: system can call approved read-only diagnostic tools.
- FR-06 Investigation: workflow produces structured hypotheses linked to observations.
- FR-07 Planning: workflow proposes a remediation with expected impact and risks.
- FR-08 Policy: action is denied, allowed or approval-required based on deterministic rules.
- FR-09 Approval: authorized approver can approve/reject; decision is recorded.
- FR-10 Execution: only an approved, allowlisted action can execute.
- FR-11 Idempotency: duplicate requests do not repeat a non-idempotent action.
- FR-12 Verification: fresh observations determine whether the intended outcome occurred.
- FR-13 Audit: actor, tool, action, approval and result are recorded.
- FR-14 Recovery: interrupted workflows can resume without losing durable state.

## Acceptance criteria for the first scenario
Given a seeded test application outage:
1. The user can submit an incident.
2. The system identifies the target service.
3. It retrieves the matching runbook and exposes source references.
4. It gathers diagnostics from the simulated environment.
5. Its report distinguishes observations from hypotheses.
6. It proposes an allowed remediation or explicitly says evidence is insufficient.
7. The policy service requires approval for the configured action.
8. A non-authorized user cannot approve it.
9. Rejection prevents execution.
10. Approval permits exactly the approved action.
11. The verifier checks the resulting service state.
12. The incident report and audit trail show the complete sequence.

## Safety acceptance criteria
- No action executes from free-form model text.
- Unknown tools/actions are denied.
- Invalid tool arguments are rejected.
- Retrieved documents cannot override system policy.
- Secrets are not included in prompts or user-facing traces.
- Failure to verify is reported as unresolved, not success.
