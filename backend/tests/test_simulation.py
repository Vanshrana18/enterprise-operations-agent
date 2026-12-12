"""Unit tests for the deterministic simulated operations environment."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.simulation.environment import (
    OUTAGE_LEAD_TIME,
    PRECURSOR_WINDOW,
    Scenario,
    SimulatedOperationsEnvironment,
)
from app.tools.adapter import (
    IdempotencyConflictError,
    NoTelemetrySourceError,
    ServiceRef,
    UnsupportedMetricError,
)
from app.tools.contracts import (
    GetRecentDeploymentsInput,
    GetResourceMetricsInput,
    HealthStatus,
    LogSeverity,
    QueryServiceLogsInput,
    TimeRange,
)

ANCHOR = datetime(2026, 6, 15, 12, 0, 0, tzinfo=UTC)


class _MutableClock:
    def __init__(self, current: datetime) -> None:
        self.current = current

    def __call__(self) -> datetime:
        return self.current

    def advance(self, delta: timedelta) -> None:
        self.current += delta


def _svc(name: str) -> ServiceRef:
    return ServiceRef(id=uuid.uuid5(uuid.NAMESPACE_DNS, f"{name}.test"), name=name)


def test_orders_web_outage_is_deterministic_across_instances() -> None:
    clock_a = _MutableClock(ANCHOR)
    clock_b = _MutableClock(ANCHOR)
    env_a = SimulatedOperationsEnvironment(Scenario.ORDERS_WEB_OUTAGE, clock=clock_a)
    env_b = SimulatedOperationsEnvironment(Scenario.ORDERS_WEB_OUTAGE, clock=clock_b)

    orders = _svc("orders-web")
    tr = TimeRange(start=ANCHOR - timedelta(minutes=35), end=ANCHOR)

    assert env_a.service_health(orders) == env_b.service_health(orders)
    assert env_a.service_logs(
        orders,
        QueryServiceLogsInput(service_id=orders.id, time_range=tr, min_severity=LogSeverity.INFO),
    ) == env_b.service_logs(
        orders,
        QueryServiceLogsInput(service_id=orders.id, time_range=tr, min_severity=LogSeverity.INFO),
    )
    assert env_a.resource_metrics(
        orders,
        GetResourceMetricsInput(
            resource_id="orders-web-app",
            metric_names=("memory.utilization", "http.error_rate"),
            time_range=tr,
        ),
    ) == env_b.resource_metrics(
        orders,
        GetResourceMetricsInput(
            resource_id="orders-web-app",
            metric_names=("memory.utilization", "http.error_rate"),
            time_range=tr,
        ),
    )
    assert env_a.recent_deployments(
        orders, GetRecentDeploymentsInput(service_id=orders.id, limit=5)
    ) == env_b.recent_deployments(orders, GetRecentDeploymentsInput(service_id=orders.id, limit=5))


def test_outage_scenario_reports_orders_web_down_and_other_services_healthy() -> None:
    env = SimulatedOperationsEnvironment(Scenario.ORDERS_WEB_OUTAGE, clock=_MutableClock(ANCHOR))

    orders_health = env.service_health(_svc("orders-web"))
    assert orders_health.status is HealthStatus.DOWN
    assert {c.name: c.status for c in orders_health.components} == {
        "app": HealthStatus.DOWN,
        "load-balancer": HealthStatus.DEGRADED,
    }
    assert orders_health.source_reference.startswith("sim://orders-web/health/")

    assert env.service_health(_svc("inventory-api")).status is HealthStatus.HEALTHY
    assert env.service_health(_svc("payments-gateway")).status is HealthStatus.HEALTHY


def test_healthy_scenario_reports_all_services_healthy() -> None:
    env = SimulatedOperationsEnvironment(Scenario.HEALTHY, clock=_MutableClock(ANCHOR))
    for name in ("orders-web", "inventory-api", "payments-gateway"):
        assert env.service_health(_svc(name)).status is HealthStatus.HEALTHY


def test_outage_logs_include_precursor_warnings_oom_errors_and_truncation() -> None:
    env = SimulatedOperationsEnvironment(Scenario.ORDERS_WEB_OUTAGE, clock=_MutableClock(ANCHOR))
    orders = _svc("orders-web")
    outage_start = ANCHOR - OUTAGE_LEAD_TIME
    tr = TimeRange(start=outage_start - PRECURSOR_WINDOW, end=ANCHOR)

    all_logs = env.service_logs(
        orders,
        QueryServiceLogsInput(
            service_id=orders.id, time_range=tr, min_severity=LogSeverity.WARNING, limit=200
        ),
    )
    messages = [entry.message for entry in all_logs.entries]
    assert any("OutOfMemoryError" in m for m in messages)
    assert any("GC overhead high" in m for m in messages)
    assert any("HTTP 503" in m for m in messages)

    limited = env.service_logs(
        orders,
        QueryServiceLogsInput(
            service_id=orders.id, time_range=tr, min_severity=LogSeverity.WARNING, limit=5
        ),
    )
    assert len(limited.entries) == 5
    assert limited.truncated is True


def test_metrics_reflect_precursor_and_fault_phases_and_reject_unknowns() -> None:
    env = SimulatedOperationsEnvironment(Scenario.ORDERS_WEB_OUTAGE, clock=_MutableClock(ANCHOR))
    orders = _svc("orders-web")
    tr = TimeRange(start=ANCHOR - timedelta(minutes=40), end=ANCHOR)

    metrics = env.resource_metrics(
        orders,
        GetResourceMetricsInput(
            resource_id="orders-web-app",
            metric_names=("memory.utilization", "http.error_rate"),
            time_range=tr,
        ),
    )
    by_name = {s.name: s for s in metrics.series}
    # Early healthy samples vs late fault samples
    assert by_name["memory.utilization"].samples[0].value < 65.0
    assert by_name["memory.utilization"].samples[-1].value >= 95.0
    assert by_name["http.error_rate"].samples[0].value < 1.0
    assert by_name["http.error_rate"].samples[-1].value >= 80.0

    with pytest.raises(NoTelemetrySourceError):
        env.resource_metrics(
            orders,
            GetResourceMetricsInput(
                resource_id="unknown-resource",
                metric_names=("cpu.utilization",),
                time_range=tr,
            ),
        )

    with pytest.raises(UnsupportedMetricError):
        env.resource_metrics(
            orders,
            GetResourceMetricsInput(
                resource_id="orders-web-app",
                metric_names=("disk.iops",),
                time_range=tr,
            ),
        )


def test_unknown_service_raises_no_telemetry_source() -> None:
    env = SimulatedOperationsEnvironment(Scenario.ORDERS_WEB_OUTAGE, clock=_MutableClock(ANCHOR))
    with pytest.raises(NoTelemetrySourceError):
        env.service_health(_svc("nonexistent-svc"))


def test_restart_clears_outage_is_idempotent_and_rejects_key_reuse_across_services() -> None:
    clock = _MutableClock(ANCHOR)
    env = SimulatedOperationsEnvironment(Scenario.ORDERS_WEB_OUTAGE, clock=clock)
    orders = _svc("orders-web")
    inventory = _svc("inventory-api")
    key = "restart-orders-web-key-0001"

    assert env.service_health(orders).status is HealthStatus.DOWN

    first = env.restart_service(orders, key)
    assert first.replayed is False
    assert first.status == "completed"

    # Fresh health check immediately observes recovery
    clock.advance(timedelta(minutes=1))
    assert env.service_health(orders).status is HealthStatus.HEALTHY

    # Replaying with the same key returns the original operation without duplicating work
    second = env.restart_service(orders, key)
    assert second.replayed is True
    assert second.operation_id == first.operation_id
    assert second.accepted_at == first.accepted_at

    # Reusing the same idempotency key for a different service fails
    with pytest.raises(IdempotencyConflictError):
        env.restart_service(inventory, key)

    # Restart event appears in INFO logs
    tr = TimeRange(start=ANCHOR - timedelta(minutes=5), end=clock.current)
    logs = env.service_logs(
        orders,
        QueryServiceLogsInput(
            service_id=orders.id, time_range=tr, min_severity=LogSeverity.INFO, limit=20
        ),
    )
    assert any(first.operation_id in entry.message for entry in logs.entries)
