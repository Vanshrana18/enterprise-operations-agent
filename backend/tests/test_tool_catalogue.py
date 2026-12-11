"""Unit tests for the allowlisted operational tool catalogue and argument validation."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.domain.permissions import Permission
from app.tools.catalogue import (
    TOOL_CATALOGUE,
    SideEffect,
    ToolArgumentError,
    ToolSpec,
    UnknownToolError,
    get_tool_spec,
    validate_tool_arguments,
)
from app.tools.contracts import GetServiceHealthInput, RestartTestServiceInput


def test_expected_mvp_tools_are_registered() -> None:
    assert set(TOOL_CATALOGUE) == {
        "get_service_health",
        "query_service_logs",
        "get_resource_metrics",
        "get_recent_deployments",
        "restart_test_service",
    }


def test_unknown_tool_is_denied() -> None:
    with pytest.raises(UnknownToolError):
        get_tool_spec("run_shell_command")
    with pytest.raises(UnknownToolError):
        validate_tool_arguments("execute_sql", {"query": "SELECT 1"})


def test_state_changing_tools_require_approval_and_idempotency_key() -> None:
    spec = get_tool_spec("restart_test_service")
    assert spec.side_effect is SideEffect.STATE_CHANGING
    assert spec.requires_approval is True
    assert spec.required_permission is Permission.REMEDIATION_EXECUTE

    with pytest.raises(ValueError, match="must require approval"):
        ToolSpec(
            name="unsafe_action",
            description="Should fail invariant",
            input_model=RestartTestServiceInput,
            side_effect=SideEffect.STATE_CHANGING,
            required_permission=Permission.REMEDIATION_EXECUTE,
            requires_approval=False,
            timeout_seconds=10.0,
        )

    with pytest.raises(ValueError, match="idempotency_key"):
        ToolSpec(
            name="missing_key_action",
            description="Should fail invariant",
            input_model=GetServiceHealthInput,
            side_effect=SideEffect.STATE_CHANGING,
            required_permission=Permission.REMEDIATION_EXECUTE,
            requires_approval=True,
            timeout_seconds=10.0,
        )


def test_valid_get_service_health_arguments() -> None:
    service_id = uuid.uuid4()
    parsed = validate_tool_arguments("get_service_health", {"service_id": str(service_id)})
    assert isinstance(parsed, GetServiceHealthInput)
    assert parsed.service_id == service_id


def test_extra_arguments_are_rejected() -> None:
    with pytest.raises(ToolArgumentError):
        validate_tool_arguments(
            "get_service_health",
            {"service_id": str(uuid.uuid4()), "shell": "rm -rf /"},
        )


def test_time_range_rejects_window_over_24_hours() -> None:
    now = datetime.now(UTC)
    with pytest.raises(ToolArgumentError):
        validate_tool_arguments(
            "query_service_logs",
            {
                "service_id": str(uuid.uuid4()),
                "time_range": {
                    "start": (now - timedelta(hours=25)).isoformat(),
                    "end": now.isoformat(),
                },
            },
        )


def test_time_range_rejects_future_end() -> None:
    now = datetime.now(UTC)
    with pytest.raises(ToolArgumentError):
        validate_tool_arguments(
            "query_service_logs",
            {
                "service_id": str(uuid.uuid4()),
                "time_range": {
                    "start": now.isoformat(),
                    "end": (now + timedelta(hours=1)).isoformat(),
                },
            },
        )


def test_strict_types_reject_string_limit() -> None:
    with pytest.raises(ToolArgumentError):
        validate_tool_arguments(
            "get_recent_deployments",
            {"service_id": str(uuid.uuid4()), "limit": "10"},
        )


def test_restart_test_service_validates_idempotency_key_pattern() -> None:
    with pytest.raises(ToolArgumentError):
        validate_tool_arguments(
            "restart_test_service",
            {
                "service_id": str(uuid.uuid4()),
                "idempotency_key": "too-short",
                "approved_action_id": str(uuid.uuid4()),
            },
        )
