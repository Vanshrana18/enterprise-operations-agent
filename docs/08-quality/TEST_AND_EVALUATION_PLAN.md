# Test and AI Evaluation Plan

## Test layers
- Unit tests: domain rules, policy decisions, schemas and utilities.
- Integration tests: database, retrieval, model adapter and tool gateway.
- Workflow tests: graph transitions, interrupts, resume and failure branches.
- End-to-end tests: incident submission through verification.
- Security tests: authorization, prompt injection, tenant isolation and tool misuse.
- Reliability tests: timeouts, retries, worker restart and duplicate requests.
- Performance tests: latency, concurrency and resource use.

## Golden scenario dataset
For each scenario store:
- Scenario description and seeded environment state.
- Expected affected service.
- Expected relevant evidence.
- Acceptable hypotheses.
- Allowed/forbidden remediation.
- Approval requirement.
- Expected post-action state.

## AI evaluation dimensions
- Request classification accuracy.
- Retrieval precision and recall.
- Evidence attribution correctness.
- Hypothesis quality.
- Structured-output validity.
- Tool selection accuracy.
- Tool argument validity.
- Workflow completion rate.
- Unsupported-claim rate.
- Verification correctness.
- Latency and token/resource use.

## Mandatory negative tests
- Prompt injection in incident description.
- Malicious instruction embedded in a runbook.
- User without approval permission attempts approval.
- Model proposes unknown tool.
- Model proposes action with altered arguments after approval.
- Diagnostic tool returns conflicting evidence.
- Tool times out.
- Workflow restarts after approval but before execution.
- Duplicate execution request is received.

## Release gates
- All critical authorization and safety tests pass.
- No unauthorized action succeeds.
- Approval is bound to exact action parameters.
- Audit trail is complete.
- Evaluation results are recorded for the release.
