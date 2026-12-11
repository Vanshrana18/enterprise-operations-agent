# User Flows

## Flow A: Submit and investigate incident
1. Engineer signs in.
2. Engineer creates incident and selects affected service.
3. Platform creates incident record and workflow.
4. Supervisor classifies request.
5. Retrieval finds runbooks and relevant past incidents.
6. Diagnostic tools gather current observations.
7. Investigator produces hypotheses with evidence references.
8. User views findings and next steps.

## Flow B: Approve remediation
1. Planner proposes an action and explains rationale, impact and risk.
2. Policy service determines approval requirement.
3. Platform creates approval request.
4. Authorized approver reviews evidence and action preview.
5. Approver approves or rejects with optional comment.
6. Workflow resumes with the recorded decision.
7. Rejection terminates execution safely.

## Flow C: Execute and verify
1. Executor receives a structured approved action.
2. Authorization and approval binding are rechecked.
3. Idempotency key is checked.
4. Allowlisted simulated operation executes.
5. Verifier obtains fresh health observations.
6. Incident is marked resolved only if verification criteria pass.
7. Otherwise it remains unresolved and escalates.

## Flow D: Insufficient evidence
1. Diagnostics return incomplete or conflicting observations.
2. Agent identifies missing evidence.
3. Workflow requests additional permitted diagnostics or asks the user for clarification.
4. No remediation is executed based solely on speculation.
