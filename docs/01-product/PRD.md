# Product Requirements Document (PRD)

## 1. Product
**Name:** Enterprise Operations Agent  
**Document status:** Draft v0.1  
**Initial release:** Controlled incident investigation and recovery MVP

## 2. Problem statement
Enterprise teams investigate operational incidents by manually switching between monitoring systems, logs, runbooks, ticket records and infrastructure tools. Information is fragmented, investigation steps are inconsistent, and recovery actions require careful authorization and verification.

The product aims to coordinate this work through a stateful AI-assisted workflow while retaining deterministic controls over permissions and execution.

## 3. Product vision
A system that can understand an operational request, gather relevant evidence, coordinate specialist investigation capabilities, recommend a safe response, execute approved actions and verify the outcome.

## 4. Target users
- **Operations engineer:** investigates incidents and performs approved remediation.
- **Incident commander/team lead:** reviews evidence, priorities and recovery plans.
- **Platform administrator:** configures integrations, permissions and policies.
- **Auditor/security reviewer:** inspects decisions, approvals and action history.

## 5. MVP use case
A user reports that a test application is unavailable. The system identifies the service, retrieves its runbook, inspects simulated health checks/logs/metrics, builds a diagnosis with evidence, proposes a safe remediation, requests approval, executes the simulated action and verifies recovery.

## 6. Goals
- Reduce manual context gathering during an incident.
- Produce traceable, evidence-backed investigation results.
- Coordinate multi-step investigation workflows.
- Prevent unauthorized or unsafe operations.
- Preserve workflow state and an auditable action history.
- Measure investigation quality and tool-use reliability.

## 7. Non-goals
- Replacing human incident commanders.
- Guaranteeing autonomous root-cause identification.
- Direct unrestricted production access.
- Supporting all enterprise systems in the MVP.
- Treating model-generated statements as authoritative evidence.

## 8. Core user journey
1. User submits incident.
2. System validates user identity and request.
3. Supervisor classifies and creates investigation workflow.
4. Retrieval component fetches relevant runbooks and past incidents.
5. Investigation tools return current simulated system evidence.
6. Agent produces hypotheses and supporting evidence.
7. Planner proposes remediation and risk.
8. Policy engine evaluates authorization and approval requirement.
9. Authorized human approves or rejects.
10. Executor performs an allowlisted simulated action.
11. Verifier checks post-action state.
12. System records final report and audit events.

## 9. Functional requirements
- FR-01: Create and track incidents.
- FR-02: Authenticate users and enforce role permissions.
- FR-03: Retrieve relevant internal knowledge with source references.
- FR-04: Query approved operational diagnostic tools.
- FR-05: Maintain a persistent investigation state.
- FR-06: Produce structured findings, hypotheses and plans.
- FR-07: Enforce deterministic action policies outside the LLM.
- FR-08: Pause for required human approval.
- FR-09: Execute only approved, allowlisted actions.
- FR-10: Verify outcomes using fresh system observations.
- FR-11: Record tool calls, approvals, decisions and results.
- FR-12: Support replayable evaluation scenarios.

## 10. Non-functional requirements
- Security: deny by default; least privilege.
- Reliability: recover interrupted workflows without duplicating actions.
- Traceability: link findings to evidence and actions to approvals.
- Performance: establish MVP baselines before setting production SLOs.
- Maintainability: modular boundaries and typed interfaces.
- Privacy: isolate tenant data and avoid unnecessary sensitive data in prompts/traces.

## 11. Success measures
- Incident workflow completion rate.
- Correctness of evidence selection.
- Root-cause hypothesis quality against labelled scenarios.
- Tool selection and execution success rate.
- Unauthorized action rate (target: zero).
- Approval-policy compliance (target: 100%).
- Verification accuracy.
- Time to produce an evidence-backed investigation.
- Cost/latency per completed investigation.

## 12. Assumptions and open questions
- Initial environment is a local, controlled simulation.
- Initial supported incident class is application availability/deployment health.
- Initial operational tools are read-only diagnostics plus a small simulated remediation tool.
- Cloud provider and ticketing integration are deferred until the local workflow is reliable.
- Exact model and embedding choices will be benchmarked on available hardware.
