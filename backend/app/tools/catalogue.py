"""The allowlisted tool catalogue.

The catalogue is the single source of truth for which tools exist. Anything not
in it is denied. Invariants checked at import time (and by tests):

* every state-changing tool requires human approval and an idempotency key;
* every tool declares the permission the caller must hold;
* every tool has a bounded timeout.

Whether a specific call is *allowed* is decided later by the deterministic
policy service and the tool gateway, using this metadata. The model never
decides it.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import Any

from pydantic import ValidationError

from app.domain.permissions import Permission
from app.tools.contracts import (
    GetRecentDeploymentsInput,
    GetResourceMetricsInput,
    GetServiceHealthInput,
    QueryServiceLogsInput,
    RestartTestServiceInput,
    ToolInput,
)

MAX_TOOL_TIMEOUT_SECONDS = 60.0


class SideEffect(StrEnum):
    READ_ONLY = "read_only"
    STATE_CHANGING = "state_changing"


@dataclass(frozen=True, slots=True)
class ToolSpec:
    name: str
    description: str
    input_model: type[ToolInput]
    side_effect: SideEffect
    required_permission: Permission
    requires_approval: bool
    timeout_seconds: float

    def __post_init__(self) -> None:
        if self.side_effect is SideEffect.STATE_CHANGING:
            if not self.requires_approval:
                raise ValueError(f"{self.name}: state-changing tools must require approval")
            if "idempotency_key" not in self.input_model.model_fields:
                raise ValueError(f"{self.name}: state-changing tools need an idempotency_key")
        if not 0 < self.timeout_seconds <= MAX_TOOL_TIMEOUT_SECONDS:
            raise ValueError(f"{self.name}: timeout must be in (0, {MAX_TOOL_TIMEOUT_SECONDS}]")


class UnknownToolError(LookupError):
    """Raised for any tool name not in the catalogue (deny by default)."""


class ToolArgumentError(ValueError):
    """Raised when tool arguments fail schema validation."""

    def __init__(self, tool_name: str, errors: list[dict[str, Any]]) -> None:
        super().__init__(f"Invalid arguments for tool '{tool_name}'")
        self.tool_name = tool_name
        self.errors = errors


def _catalogue(*specs: ToolSpec) -> Mapping[str, ToolSpec]:
    names = [s.name for s in specs]
    if len(names) != len(set(names)):
        raise ValueError("duplicate tool names in catalogue")
    return MappingProxyType({s.name: s for s in specs})


TOOL_CATALOGUE: Mapping[str, ToolSpec] = _catalogue(
    ToolSpec(
        name="get_service_health",
        description="Current health status of a service and its components.",
        input_model=GetServiceHealthInput,
        side_effect=SideEffect.READ_ONLY,
        required_permission=Permission.DIAGNOSTICS_READ,
        requires_approval=False,
        timeout_seconds=10.0,
    ),
    ToolSpec(
        name="query_service_logs",
        description="Log entries for a service within a bounded time window.",
        input_model=QueryServiceLogsInput,
        side_effect=SideEffect.READ_ONLY,
        required_permission=Permission.DIAGNOSTICS_READ,
        requires_approval=False,
        timeout_seconds=15.0,
    ),
    ToolSpec(
        name="get_resource_metrics",
        description="Metric samples for a resource within a bounded time window.",
        input_model=GetResourceMetricsInput,
        side_effect=SideEffect.READ_ONLY,
        required_permission=Permission.DIAGNOSTICS_READ,
        requires_approval=False,
        timeout_seconds=15.0,
    ),
    ToolSpec(
        name="get_recent_deployments",
        description="Recent deployments of a service.",
        input_model=GetRecentDeploymentsInput,
        side_effect=SideEffect.READ_ONLY,
        required_permission=Permission.DIAGNOSTICS_READ,
        requires_approval=False,
        timeout_seconds=10.0,
    ),
    ToolSpec(
        name="restart_test_service",
        description="Restart a service in the simulated test environment.",
        input_model=RestartTestServiceInput,
        side_effect=SideEffect.STATE_CHANGING,
        required_permission=Permission.REMEDIATION_EXECUTE,
        requires_approval=True,
        timeout_seconds=30.0,
    ),
)


def get_tool_spec(name: str) -> ToolSpec:
    try:
        return TOOL_CATALOGUE[name]
    except KeyError:
        raise UnknownToolError(f"Tool '{name}' is not in the allowlisted catalogue") from None


def validate_tool_arguments(name: str, arguments: Mapping[str, Any]) -> ToolInput:
    """Validate raw (e.g. model-proposed JSON) arguments against the tool's schema."""
    spec = get_tool_spec(name)
    try:
        return spec.input_model.model_validate_json(_to_json(arguments))
    except ValidationError as exc:
        errors = [
            {"loc": [str(p) for p in e["loc"]], "msg": e["msg"], "type": e["type"]}
            for e in exc.errors()
        ]
        raise ToolArgumentError(name, errors) from None


def _to_json(arguments: Mapping[str, Any]) -> str:
    # Model-proposed arguments arrive as JSON. Validating in JSON mode keeps strict typing
    # (no int-from-str coercion) while still parsing ISO-8601 datetimes and UUID strings.
    return json.dumps(dict(arguments), default=str)
