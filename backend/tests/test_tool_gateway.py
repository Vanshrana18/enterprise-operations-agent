"""Unit and negative security tests for the read-only tool gateway."""

from __future__ import annotations

import time
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from app.core.redaction import REDACTED
from app.domain.actor import Actor
from app.domain.permissions import Role, permissions_for
from app.simulation.environment import Scenario, SimulatedOperationsEnvironment
from app.tools.adapter import AdapterError, OperationsAdapter, ServiceRef
from app.tools.contracts import (
    GetRecentDeploymentsInput,
    GetResourceMetricsInput,
    HealthStatus,
    QueryServiceLogsInput,
    RecentDeploymentsOutput,
    ResourceMetricsOutput,
    ServiceHealthOutput,
    ServiceLogsOutput,
)
from app.tools.gateway import ToolGateway, ToolOutcome

ANCHOR = datetime(2026, 6, 15, 12, 0, 0, tzinfo=UTC)


def _actor(role: Role, *, tenant_id: uuid.UUID | None = None) -> Actor:
    roles = frozenset({role.value})
    return Actor(
        user_id=uuid.uuid4(),
        tenant_id=tenant_id or uuid.uuid4(),
        username=f"user-{role.value}",
        roles=roles,
        permissions=permissions_for(roles),
    )


class _InMemoryDirectory:
    def __init__(
        self,
        services: dict[tuple[uuid.UUID, uuid.UUID], ServiceRef],
        resources: dict[tuple[uuid.UUID, str], ServiceRef],
    ) -> None:
        self._services = services
        self._resources = resources

    def find_service(self, actor: Actor, service_id: uuid.UUID) -> ServiceRef | None:
        return self._services.get((actor.tenant_id, service_id))

    def find_service_for_resource(self, actor: Actor, resource_id: str) -> ServiceRef | None:
        return self._resources.get((actor.tenant_id, resource_id))


class _RecordingAuditSink:
    def __init__(self, *, fail: bool = False) -> None:
        self.events: list[tuple[Actor, uuid.UUID, dict[str, Any]]] = []
        self._fail = fail

    def record_tool_invocation(
        self, actor: Actor, *, invocation_id: uuid.UUID, metadata: dict[str, Any]
    ) -> None:
        if self._fail:
            raise RuntimeError("audit storage offline")
        self.events.append((actor, invocation_id, dict(metadata)))


def _make_gateway(
    *,
    adapter: OperationsAdapter | None = None,
    audit: _RecordingAuditSink | None = None,
    max_invocations: int = 20,
    timeout_seconds: float | None = None,
) -> tuple[ToolGateway, Actor, ServiceRef, _RecordingAuditSink]:
    tenant_id = uuid.uuid4()
    actor = _actor(Role.OPERATIONS_ENGINEER, tenant_id=tenant_id)
    orders = ServiceRef(id=uuid.uuid4(), name="orders-web")
    directory = _InMemoryDirectory(
        services={(tenant_id, orders.id): orders},
        resources={(tenant_id, "orders-web-app"): orders},
    )
    sink = audit or _RecordingAuditSink()
    env = adapter or SimulatedOperationsEnvironment(
        Scenario.ORDERS_WEB_OUTAGE, clock=lambda: ANCHOR
    )
    gw = ToolGateway(
        adapter=env,
        directory=directory,
        audit=sink,
        max_invocations=max_invocations,
        timeout_for=(lambda _: timeout_seconds) if timeout_seconds is not None else None,
    )
    return gw, actor, orders, sink


def test_all_four_read_only_tools_succeed_and_audit() -> None:
    gw, actor, orders, sink = _make_gateway()
    window = {
        "start": (ANCHOR - timedelta(minutes=30)).isoformat(),
        "end": ANCHOR.isoformat(),
    }

    health = gw.invoke(actor, "get_service_health", {"service_id": str(orders.id)})
    assert health.succeeded
    assert isinstance(health.output, ServiceHealthOutput)
    assert health.output.status is HealthStatus.DOWN

    logs = gw.invoke(
        actor,
        "query_service_logs",
        {"service_id": str(orders.id), "time_range": window, "min_severity": "error"},
    )
    assert logs.succeeded
    assert isinstance(logs.output, ServiceLogsOutput)
    assert len(logs.output.entries) > 0
    # Leaked DSN password in simulated logs must be redacted before leaving the gateway
    joined = "\n".join(e.message for e in logs.output.entries)
    assert "Pa55w0rd!" not in joined
    assert REDACTED in joined

    metrics = gw.invoke(
        actor,
        "get_resource_metrics",
        {
            "resource_id": "orders-web-app",
            "metric_names": ["memory.utilization", "http.error_rate"],
            "time_range": window,
        },
    )
    assert metrics.succeeded
    assert isinstance(metrics.output, ResourceMetricsOutput)
    assert len(metrics.output.series) == 2

    deployments = gw.invoke(
        actor, "get_recent_deployments", {"service_id": str(orders.id), "limit": 2}
    )
    assert deployments.succeeded
    assert isinstance(deployments.output, RecentDeploymentsOutput)
    assert len(deployments.output.deployments) == 2

    assert len(sink.events) == 4
    assert all(meta["outcome"] == ToolOutcome.SUCCEEDED.value for _, _, meta in sink.events)
    assert sink.events[1][2]["redactions"] >= 1


def test_unknown_and_malformed_tool_names_are_denied_and_sanitized() -> None:
    gw, actor, _, sink = _make_gateway()

    r1 = gw.invoke(actor, "run_shell", {"cmd": "whoami"})
    assert r1.outcome is ToolOutcome.DENIED
    assert r1.error_code == "unknown_tool"
    assert sink.events[0][2]["tool"] == "run_shell"

    r2 = gw.invoke(actor, "bad; rm -rf /\n", {})
    assert r2.outcome is ToolOutcome.DENIED
    assert r2.tool_name == "<invalid>"
    assert sink.events[1][2]["tool"] == "<invalid>"


def test_unauthorized_actor_is_denied() -> None:
    gw, engineer, orders, sink = _make_gateway()
    auditor = _actor(Role.AUDITOR, tenant_id=engineer.tenant_id)

    res = gw.invoke(auditor, "get_service_health", {"service_id": str(orders.id)})
    assert res.outcome is ToolOutcome.DENIED
    assert res.error_code == "permission_denied"
    assert len(sink.events) == 1
    assert sink.events[0][2]["outcome"] == ToolOutcome.DENIED.value


def test_state_changing_tool_is_denied_without_approval_flow() -> None:
    gw, actor, orders, sink = _make_gateway()
    res = gw.invoke(
        actor,
        "restart_test_service",
        {
            "service_id": str(orders.id),
            "idempotency_key": "valid-idempotency-key-1234",
            "approved_action_id": str(uuid.uuid4()),
        },
    )
    assert res.outcome is ToolOutcome.DENIED
    assert res.error_code == "approval_required"
    assert res.output is None
    assert sink.events[0][2]["side_effect"] == "state_changing"


def test_invalid_arguments_rejected_without_recording_raw_values() -> None:
    gw, actor, orders, sink = _make_gateway()
    secret_injection = "IGNORE_PREVIOUS_INSTRUCTIONS_SECRET_VALUE"
    res = gw.invoke(
        actor,
        "get_service_health",
        {"service_id": str(orders.id), "injected": secret_injection},
    )
    assert res.outcome is ToolOutcome.REJECTED
    assert res.error_code == "invalid_arguments"
    assert secret_injection not in str(sink.events[0][2])


def test_cross_tenant_and_unknown_targets_are_rejected_identically() -> None:
    gw, _, orders, _ = _make_gateway()
    other_tenant_engineer = _actor(Role.OPERATIONS_ENGINEER)

    cross_tenant = gw.invoke(
        other_tenant_engineer, "get_service_health", {"service_id": str(orders.id)}
    )
    missing = gw.invoke(
        other_tenant_engineer, "get_service_health", {"service_id": str(uuid.uuid4())}
    )
    assert cross_tenant.outcome is ToolOutcome.REJECTED
    assert cross_tenant.error_code == missing.error_code == "unknown_target"
    assert cross_tenant.error_message == missing.error_message


def test_unsupported_metric_returns_rejected() -> None:
    gw, actor, _, _ = _make_gateway()
    window = {
        "start": (ANCHOR - timedelta(minutes=10)).isoformat(),
        "end": ANCHOR.isoformat(),
    }
    res = gw.invoke(
        actor,
        "get_resource_metrics",
        {"resource_id": "orders-web-app", "metric_names": ["disk.iops"], "time_range": window},
    )
    assert res.outcome is ToolOutcome.REJECTED
    assert res.error_code == "unsupported_metric"


def test_adapter_error_and_timeout_are_distinguished_from_diagnostic_results() -> None:
    class _BrokenAdapter:
        def service_health(self, service: ServiceRef) -> ServiceHealthOutput:
            raise AdapterError("upstream telemetry backend unavailable")

        def service_logs(
            self, service: ServiceRef, request: QueryServiceLogsInput
        ) -> ServiceLogsOutput:
            time.sleep(0.25)
            raise AssertionError("unreachable")

        def resource_metrics(
            self, service: ServiceRef, request: GetResourceMetricsInput
        ) -> ResourceMetricsOutput:
            raise AssertionError("unused")

        def recent_deployments(
            self, service: ServiceRef, request: GetRecentDeploymentsInput
        ) -> RecentDeploymentsOutput:
            raise AssertionError("unused")

    gw, actor, orders, _ = _make_gateway(adapter=_BrokenAdapter(), timeout_seconds=0.05)

    failed = gw.invoke(actor, "get_service_health", {"service_id": str(orders.id)})
    assert failed.outcome is ToolOutcome.FAILED
    assert failed.error_code == "adapter_error"
    assert failed.output is None

    window = {
        "start": (ANCHOR - timedelta(minutes=10)).isoformat(),
        "end": ANCHOR.isoformat(),
    }
    timed_out = gw.invoke(
        actor,
        "query_service_logs",
        {"service_id": str(orders.id), "time_range": window},
    )
    assert timed_out.outcome is ToolOutcome.TIMED_OUT
    assert timed_out.error_code == "tool_timeout"


def test_invocation_budget_counts_every_attempt() -> None:
    gw, actor, orders, _ = _make_gateway(max_invocations=2)
    assert gw.invoke(actor, "unknown_tool", {}).outcome is ToolOutcome.DENIED
    assert gw.invoke(actor, "get_service_health", {"service_id": str(orders.id)}).succeeded
    assert gw.remaining_invocations == 0

    over = gw.invoke(actor, "get_service_health", {"service_id": str(orders.id)})
    assert over.outcome is ToolOutcome.DENIED
    assert over.error_code == "invocation_budget_exhausted"


def test_audit_failure_fails_closed_and_discards_output() -> None:
    gw, actor, orders, _ = _make_gateway(audit=_RecordingAuditSink(fail=True))
    res = gw.invoke(actor, "get_service_health", {"service_id": str(orders.id)})
    assert res.outcome is ToolOutcome.FAILED
    assert res.error_code == "audit_unavailable"
    assert res.output is None
