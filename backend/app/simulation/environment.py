"""Deterministic simulated operations environment (Roadmap Stage 1).

A local, controlled stand-in for monitoring, logging and deployment systems. It
implements :class:`app.tools.adapter.OperationsAdapter` so the tool gateway, the
investigation workflow and evaluations can run without any real infrastructure.

Determinism: every observation is a pure function of the scenario, the
environment's anchor time (the clock value at construction) and the query.
Jitter uses CRC32 (stable across processes), never Python's randomized ``hash``
or a random generator, so evaluation scenarios are replayable (PRD FR-12).

State: held in memory, per process. Restarting the API resets the scenario.
That is intentional for a controlled simulation; durable action records belong
to the execution ledger introduced in Stage 4.
"""

from __future__ import annotations

import math
import threading
import uuid
import zlib
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from enum import StrEnum

from app.core.clock import Clock, utc_now
from app.tools.adapter import (
    IdempotencyConflictError,
    NoTelemetrySourceError,
    ServiceRef,
    UnsupportedMetricError,
)
from app.tools.contracts import (
    ComponentHealth,
    Deployment,
    DeploymentStatus,
    GetRecentDeploymentsInput,
    GetResourceMetricsInput,
    HealthStatus,
    LogEntry,
    LogSeverity,
    MetricSample,
    MetricSeries,
    QueryServiceLogsInput,
    RecentDeploymentsOutput,
    ResourceMetricsOutput,
    RestartTestServiceOutput,
    ServiceHealthOutput,
    ServiceLogsOutput,
)


class Scenario(StrEnum):
    HEALTHY = "healthy"
    ORDERS_WEB_OUTAGE = "orders_web_outage"


OUTAGE_LEAD_TIME = timedelta(minutes=20)
"""How long before environment start the orders-web outage began."""

PRECURSOR_WINDOW = timedelta(minutes=10)
"""Warning signs (heap pressure) appear this long before the outage."""

MAX_METRIC_SAMPLES = 120

_EPOCH = datetime(2026, 1, 1, tzinfo=UTC)
_MINUTE = timedelta(minutes=1)
_OPERATION_NAMESPACE = uuid.UUID("5d0c8f4e-4a43-4c0e-9a39-1f6f2b8f7a10")

_SEVERITY_RANK = {
    LogSeverity.DEBUG: 0,
    LogSeverity.INFO: 1,
    LogSeverity.WARNING: 2,
    LogSeverity.ERROR: 3,
    LogSeverity.CRITICAL: 4,
}

METRIC_UNITS: dict[str, str] = {
    "cpu.utilization": "percent",
    "memory.utilization": "percent",
    "http.error_rate": "percent",
    "http.latency_p95": "ms",
}

# Baseline value per metric for each phase of a fault.
_METRIC_BASELINES: dict[str, dict[str, float]] = {
    "cpu.utilization": {"healthy": 30.0, "precursor": 55.0, "fault": 93.0},
    "memory.utilization": {"healthy": 55.0, "precursor": 86.0, "fault": 97.0},
    "http.error_rate": {"healthy": 0.2, "precursor": 1.5, "fault": 82.0},
    "http.latency_p95": {"healthy": 120.0, "precursor": 450.0, "fault": 5000.0},
}


@dataclass(frozen=True, slots=True)
class _DeploymentSpec:
    deployment_id: str
    version: str
    age: timedelta
    status: DeploymentStatus


@dataclass(frozen=True, slots=True)
class _ServiceProfile:
    components: tuple[str, ...]
    resources: tuple[str, ...]
    deployments: tuple[_DeploymentSpec, ...]  # newest first


# Mirrors the development seed services (app/devtools/seed.py).
PROFILES: dict[str, _ServiceProfile] = {
    "orders-web": _ServiceProfile(
        components=("app", "load-balancer"),
        resources=("orders-web-app", "orders-web-lb"),
        deployments=(
            _DeploymentSpec("dep-ow-0142", "2.4.0", timedelta(days=3), DeploymentStatus.SUCCEEDED),
            _DeploymentSpec("dep-ow-0139", "2.3.2", timedelta(days=10), DeploymentStatus.SUCCEEDED),
            _DeploymentSpec(
                "dep-ow-0137", "2.3.1", timedelta(days=12), DeploymentStatus.ROLLED_BACK
            ),
        ),
    ),
    "inventory-api": _ServiceProfile(
        components=("app", "database"),
        resources=("inventory-api-app", "inventory-db"),
        deployments=(
            _DeploymentSpec("dep-inv-0088", "1.8.0", timedelta(days=2), DeploymentStatus.SUCCEEDED),
        ),
    ),
    "payments-gateway": _ServiceProfile(
        components=("app",),
        resources=("payments-gateway-app",),
        deployments=(
            _DeploymentSpec(
                "dep-pay-0301", "5.1.4", timedelta(days=21), DeploymentStatus.SUCCEEDED
            ),
        ),
    ),
}


@dataclass(slots=True)
class _Fault:
    """A memory-exhaustion fault that a service restart clears."""

    started_at: datetime
    cleared_at: datetime | None = None

    def active_at(self, t: datetime) -> bool:
        return self.started_at <= t and (self.cleared_at is None or t < self.cleared_at)

    def precursor_at(self, t: datetime) -> bool:
        return self.started_at - PRECURSOR_WINDOW <= t < self.started_at


@dataclass(frozen=True, slots=True)
class _RestartRecord:
    service_name: str
    operation_id: str
    accepted_at: datetime


def _minute_index(t: datetime) -> int:
    return int((t - _EPOCH).total_seconds() // 60)


def _ceil_to(t: datetime, step: timedelta) -> datetime:
    step_s = step.total_seconds()
    return _EPOCH + timedelta(seconds=math.ceil((t - _EPOCH).total_seconds() / step_s) * step_s)


def _jitter(key: str, index: int, modulo: int) -> int:
    return zlib.crc32(f"{key}:{index}".encode()) % modulo


class SimulatedOperationsEnvironment:
    """In-memory, deterministic operations backend for the MVP incident scenario."""

    def __init__(
        self, scenario: Scenario = Scenario.ORDERS_WEB_OUTAGE, *, clock: Clock = utc_now
    ) -> None:
        self.scenario = scenario
        self._clock = clock
        self._lock = threading.Lock()
        self.anchor = clock()
        self._faults: dict[str, _Fault] = {}
        self._restarts_by_key: dict[str, _RestartRecord] = {}
        self._restarts_by_service: dict[str, list[_RestartRecord]] = {}
        if scenario is Scenario.ORDERS_WEB_OUTAGE:
            self._faults["orders-web"] = _Fault(started_at=self.anchor - OUTAGE_LEAD_TIME)

    # ------------------------------------------------------------------ helpers

    @staticmethod
    def _profile(service: ServiceRef) -> _ServiceProfile:
        profile = PROFILES.get(service.name)
        if profile is None:
            raise NoTelemetrySourceError(f"No telemetry source for service '{service.name}'.")
        return profile

    def _snapshot(self, service: ServiceRef) -> tuple[_ServiceProfile, datetime, _Fault | None]:
        """Read profile, current time and a copy of the fault under the lock."""
        with self._lock:
            profile = self._profile(service)
            fault = self._faults.get(service.name)
            return profile, self._clock(), (replace(fault) if fault else None)

    # ------------------------------------------------------------------ health

    def service_health(self, service: ServiceRef) -> ServiceHealthOutput:
        profile, now, fault = self._snapshot(service)
        down = fault is not None and fault.active_at(now)
        return ServiceHealthOutput(
            service_id=service.id,
            service_name=service.name,
            status=HealthStatus.DOWN if down else HealthStatus.HEALTHY,
            observed_at=now,
            components=tuple(self._component_health(c, down) for c in profile.components),
            source_reference=f"sim://{service.name}/health/{now:%Y%m%dT%H%M%S}Z",
        )

    @staticmethod
    def _component_health(component: str, service_down: bool) -> ComponentHealth:
        if not service_down:
            return ComponentHealth(name=component, status=HealthStatus.HEALTHY, detail="ok")
        if component == "app":
            return ComponentHealth(
                name=component,
                status=HealthStatus.DOWN,
                detail="process unresponsive; health endpoint returned HTTP 503",
            )
        if component == "load-balancer":
            return ComponentHealth(
                name=component,
                status=HealthStatus.DEGRADED,
                detail="0 of 2 upstream targets passing health checks",
            )
        return ComponentHealth(name=component, status=HealthStatus.HEALTHY, detail="ok")

    # ------------------------------------------------------------------ logs

    def service_logs(
        self, service: ServiceRef, request: QueryServiceLogsInput
    ) -> ServiceLogsOutput:
        profile, now, fault = self._snapshot(service)
        with self._lock:
            restarts = tuple(self._restarts_by_service.get(service.name, ()))

        start = request.time_range.start
        end = min(request.time_range.end, now)
        min_rank = _SEVERITY_RANK[request.min_severity]

        entries: list[LogEntry] = []
        t = _ceil_to(start, _MINUTE)
        while t <= end:
            for seq, (severity, component, message) in enumerate(
                self._log_lines_at(service.name, profile, fault, t)
            ):
                if _SEVERITY_RANK[severity] >= min_rank:
                    entries.append(
                        LogEntry(
                            timestamp=t,
                            severity=severity,
                            component=component,
                            message=message,
                            source_reference=f"sim://{service.name}/logs/{t:%Y%m%dT%H%M}Z/{seq}",
                        )
                    )
            t += _MINUTE

        if _SEVERITY_RANK[LogSeverity.INFO] >= min_rank:
            for record in restarts:
                if start <= record.accepted_at <= end:
                    entries.append(
                        LogEntry(
                            timestamp=record.accepted_at,
                            severity=LogSeverity.INFO,
                            component="app",
                            message=f"service restarted (operation {record.operation_id})",
                            source_reference=f"sim://{service.name}/ops/{record.operation_id}",
                        )
                    )

        entries.sort(key=lambda e: (e.timestamp, e.source_reference), reverse=True)
        return ServiceLogsOutput(
            service_id=service.id,
            service_name=service.name,
            observed_at=now,
            entries=tuple(entries[: request.limit]),
            truncated=len(entries) > request.limit,
        )

    @staticmethod
    def _log_lines_at(
        name: str, profile: _ServiceProfile, fault: _Fault | None, t: datetime
    ) -> list[tuple[LogSeverity, str, str]]:
        idx = _minute_index(t)
        if fault is not None and fault.active_at(t):
            lines = [
                (
                    LogSeverity.ERROR,
                    "app",
                    "java.lang.OutOfMemoryError: Java heap space (request handler pool)",
                ),
                (
                    LogSeverity.WARNING,
                    "app",
                    "connection pool exhausted (active=50, max=50); requests queued",
                ),
            ]
            if "load-balancer" in profile.components:
                lines.append(
                    (
                        LogSeverity.CRITICAL,
                        "load-balancer",
                        f"health check failed for upstream {name}-app: HTTP 503 after 2000ms",
                    )
                )
            if idx % 5 == 0:
                # Realistic noise that also leaks a credential: exercises redaction and
                # gives the investigator a plausible but secondary signal.
                lines.append(
                    (
                        LogSeverity.ERROR,
                        "app",
                        "inventory cache refresh timed out after 30s "
                        "(dsn=postgres://orders_app:Pa55w0rd!@inventory-db:5432/inventory)",
                    )
                )
            return lines
        if fault is not None and fault.precursor_at(t) and idx % 2 == 0:
            heap = 86 + _jitter(name, idx, 8)
            return [(LogSeverity.WARNING, "app", f"GC overhead high: heap usage {heap}% of max")]
        if idx % 5 == 0:
            latency = 110 + _jitter(name, idx, 30)
            return [(LogSeverity.INFO, "app", f"heartbeat ok (p95 latency {latency}ms)")]
        return []

    # ------------------------------------------------------------------ metrics

    def resource_metrics(
        self, service: ServiceRef, request: GetResourceMetricsInput
    ) -> ResourceMetricsOutput:
        profile, now, fault = self._snapshot(service)
        if request.resource_id not in profile.resources:
            raise NoTelemetrySourceError(
                f"No telemetry source for resource '{request.resource_id}'."
            )
        unknown = sorted({m for m in request.metric_names if m not in METRIC_UNITS})
        if unknown:
            raise UnsupportedMetricError(
                f"Unsupported metric(s): {', '.join(unknown)}. "
                f"Supported: {', '.join(sorted(METRIC_UNITS))}."
            )

        start = request.time_range.start
        end = min(request.time_range.end, now)
        window_minutes = max((end - start) / _MINUTE, 1.0)
        step = timedelta(minutes=max(1, math.ceil(window_minutes / MAX_METRIC_SAMPLES)))

        series: list[MetricSeries] = []
        for metric in dict.fromkeys(request.metric_names):  # de-duplicate, keep order
            samples: list[MetricSample] = []
            t = _ceil_to(start, step)
            while t <= end:
                samples.append(
                    MetricSample(
                        timestamp=t,
                        value=self._metric_value(request.resource_id, metric, fault, t),
                    )
                )
                t += step
            series.append(
                MetricSeries(
                    name=metric,
                    unit=METRIC_UNITS[metric],
                    step_seconds=int(step.total_seconds()),
                    samples=tuple(samples),
                )
            )
        return ResourceMetricsOutput(
            resource_id=request.resource_id,
            service_id=service.id,
            observed_at=now,
            series=tuple(series),
            source_reference=f"sim://{service.name}/metrics/{request.resource_id}",
        )

    @staticmethod
    def _metric_value(resource_id: str, metric: str, fault: _Fault | None, t: datetime) -> float:
        if fault is not None and fault.active_at(t):
            phase = "fault"
        elif fault is not None and fault.precursor_at(t):
            phase = "precursor"
        else:
            phase = "healthy"
        base = _METRIC_BASELINES[metric][phase]
        jitter = _jitter(f"{resource_id}:{metric}", _minute_index(t), 5)  # 0..4 => +0..4 %
        value = base * (1 + jitter / 100)
        if METRIC_UNITS[metric] == "percent":
            value = min(value, 100.0)
        return round(value, 2)

    # ------------------------------------------------------------------ deployments

    def recent_deployments(
        self, service: ServiceRef, request: GetRecentDeploymentsInput
    ) -> RecentDeploymentsOutput:
        profile, now, _ = self._snapshot(service)
        return RecentDeploymentsOutput(
            service_id=service.id,
            service_name=service.name,
            observed_at=now,
            deployments=tuple(
                Deployment(
                    deployment_id=spec.deployment_id,
                    version=spec.version,
                    deployed_at=self.anchor - spec.age,
                    status=spec.status,
                    source_reference=f"sim://{service.name}/deployments/{spec.deployment_id}",
                )
                for spec in profile.deployments[: request.limit]
            ),
        )

    # ------------------------------------------------------------------ simulated action

    def restart_service(
        self, service: ServiceRef, idempotency_key: str
    ) -> RestartTestServiceOutput:
        """Restart a simulated service. Idempotent per ``idempotency_key``.

        Not reachable through the tool gateway until the approval workflow exists
        (Stage 4): the gateway denies every state-changing tool today.
        """
        with self._lock:
            self._profile(service)
            existing = self._restarts_by_key.get(idempotency_key)
            if existing is not None:
                if existing.service_name != service.name:
                    raise IdempotencyConflictError(
                        "Idempotency key was already used for a different service."
                    )
                return RestartTestServiceOutput(
                    operation_id=existing.operation_id,
                    service_id=service.id,
                    status="completed",
                    accepted_at=existing.accepted_at,
                    replayed=True,
                )
            now = self._clock()
            fault = self._faults.get(service.name)
            if fault is not None and fault.active_at(now):
                fault.cleared_at = now
            record = _RestartRecord(
                service_name=service.name,
                operation_id=f"op-{uuid.uuid5(_OPERATION_NAMESPACE, idempotency_key).hex[:16]}",
                accepted_at=now,
            )
            self._restarts_by_key[idempotency_key] = record
            self._restarts_by_service.setdefault(service.name, []).append(record)
        return RestartTestServiceOutput(
            operation_id=record.operation_id,
            service_id=service.id,
            status="completed",
            accepted_at=record.accepted_at,
            replayed=False,
        )
