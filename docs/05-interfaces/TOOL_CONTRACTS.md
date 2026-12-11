# Operational Tool Contracts

Tools are capabilities, not arbitrary command execution. Each tool must have a narrow schema, explicit permissions, bounded resource usage and an audit record.

## Initial read-only tools
### `get_service_health`
Input: `service_id`  
Output: service status, observation timestamp, component health and source reference.

### `query_service_logs`
Input: `service_id`, bounded time range, severity filter, result limit  
Output: matching log observations with timestamps and source references.

### `get_resource_metrics`
Input: `resource_id`, metric names, bounded time range  
Output: metric samples or aggregates with timestamps.

### `get_recent_deployments`
Input: `service_id`, result limit  
Output: deployment identifiers, versions, timestamps and status.

## Initial simulated action
### `restart_test_service`
Input: `service_id`, `idempotency_key`, `approved_action_id`  
Output: operation ID, accepted status and result.

## Mandatory controls
- Validate schema and ranges.
- Check actor/service permissions.
- Verify approval is for the exact action and arguments.
- Reject unknown service IDs and actions.
- Enforce timeouts and result limits.
- Record caller, arguments (redacted as needed), result and timestamp.
- Never expose arbitrary shell, SQL or unrestricted cloud command execution to an LLM.
