"""Port between the tool gateway and an operations backend.

The gateway talks to an ``OperationsAdapter``; the MVP implementation is the
deterministic simulator in ``app.simulation``. Real integrations (cloud, APM,
log stores) will implement the same protocol later.

Adapters never see the database, the actor or the raw model output: the
gateway resolves the target service (tenant-scoped) and validates arguments
before calling them.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Protocol

from app.tools.contracts import (
    GetRecentDeploymentsInput,
    GetResourceMetricsInput,
    QueryServiceLogsInput,
    RecentDeploymentsOutput,
    ResourceMetricsOutput,
    ServiceHealthOutput,
    ServiceLogsOutput,
)


@dataclass(frozen=True, slots=True)
class ServiceRef:
    """A service the gateway has already resolved and authorized for the actor's tenant."""

    id: uuid.UUID
    name: str


class AdapterError(Exception):
    """Base class for expected adapter failures. ``code`` is stable and client-safe."""

    code = "adapter_error"


class NoTelemetrySourceError(AdapterError):
    """The backend has no data source for the requested service or resource."""

    code = "no_telemetry_source"


class UnsupportedMetricError(AdapterError):
    """A requested metric name is syntactically valid but not offered by the backend."""

    code = "unsupported_metric"


class IdempotencyConflictError(AdapterError):
    """An idempotency key was reused for a different operation."""

    code = "idempotency_conflict"


class OperationsAdapter(Protocol):
    """Read-only diagnostic capabilities (TOOL_CONTRACTS.md)."""

    def service_health(self, service: ServiceRef) -> ServiceHealthOutput: ...

    def service_logs(
        self, service: ServiceRef, request: QueryServiceLogsInput
    ) -> ServiceLogsOutput: ...

    def resource_metrics(
        self, service: ServiceRef, request: GetResourceMetricsInput
    ) -> ResourceMetricsOutput: ...

    def recent_deployments(
        self, service: ServiceRef, request: GetRecentDeploymentsInput
    ) -> RecentDeploymentsOutput: ...
