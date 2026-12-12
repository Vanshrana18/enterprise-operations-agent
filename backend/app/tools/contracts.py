"""Input and output schemas for the initial operational tools.

Input models are the validation boundary for arguments proposed by a model.
All of them forbid unknown fields, use strict types (no silent coercion from
model-generated strings) and bound every range, limit and list length.

Output models are what the gateway returns. Every observation carries a
timestamp and a ``source_reference`` so findings can cite their evidence.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

MAX_QUERY_WINDOW = timedelta(hours=24)
MAX_CLOCK_SKEW = timedelta(minutes=5)
MAX_LOG_RESULTS = 200
MAX_DEPLOYMENT_RESULTS = 50
MAX_METRIC_NAMES = 10

ResourceId = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9-]{0,62}$")]
MetricName = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_.]{0,63}$")]
IdempotencyKey = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{16,128}$")]


class ToolInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class LogSeverity(StrEnum):
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class TimeRange(ToolInput):
    """A bounded, timezone-aware, past-facing time window."""

    start: datetime
    end: datetime

    @model_validator(mode="after")
    def _bounded(self) -> Self:
        if self.start.tzinfo is None or self.end.tzinfo is None:
            raise ValueError("start and end must be timezone-aware")
        if self.start >= self.end:
            raise ValueError("start must be before end")
        if self.end - self.start > MAX_QUERY_WINDOW:
            raise ValueError(f"time range must not exceed {MAX_QUERY_WINDOW}")
        if self.end > datetime.now(UTC) + MAX_CLOCK_SKEW:
            raise ValueError("end must not be in the future")
        return self


class GetServiceHealthInput(ToolInput):
    service_id: uuid.UUID


class QueryServiceLogsInput(ToolInput):
    service_id: uuid.UUID
    time_range: TimeRange
    min_severity: LogSeverity = LogSeverity.WARNING
    limit: int = Field(default=50, ge=1, le=MAX_LOG_RESULTS)


class GetResourceMetricsInput(ToolInput):
    resource_id: ResourceId
    metric_names: tuple[MetricName, ...] = Field(min_length=1, max_length=MAX_METRIC_NAMES)
    time_range: TimeRange


class GetRecentDeploymentsInput(ToolInput):
    service_id: uuid.UUID
    limit: int = Field(default=10, ge=1, le=MAX_DEPLOYMENT_RESULTS)


class RestartTestServiceInput(ToolInput):
    """Simulated remediation. ``approved_action_id`` is the ActionRequest ID (SPEC_REVIEW I-5)."""

    service_id: uuid.UUID
    idempotency_key: IdempotencyKey
    approved_action_id: uuid.UUID


# --------------------------------------------------------------------------- outputs


class ToolOutput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class HealthStatus(StrEnum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    DOWN = "down"


class DeploymentStatus(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    ROLLED_BACK = "rolled_back"


class ComponentHealth(ToolOutput):
    name: str
    status: HealthStatus
    detail: str


class ServiceHealthOutput(ToolOutput):
    service_id: uuid.UUID
    service_name: str
    status: HealthStatus
    observed_at: datetime
    components: tuple[ComponentHealth, ...]
    source_reference: str


class LogEntry(ToolOutput):
    timestamp: datetime
    severity: LogSeverity
    component: str
    message: str
    source_reference: str


class ServiceLogsOutput(ToolOutput):
    service_id: uuid.UUID
    service_name: str
    observed_at: datetime
    entries: tuple[LogEntry, ...]
    truncated: bool


class MetricSample(ToolOutput):
    timestamp: datetime
    value: float


class MetricSeries(ToolOutput):
    name: str
    unit: str
    step_seconds: int
    samples: tuple[MetricSample, ...]


class ResourceMetricsOutput(ToolOutput):
    resource_id: str
    service_id: uuid.UUID
    observed_at: datetime
    series: tuple[MetricSeries, ...]
    source_reference: str


class Deployment(ToolOutput):
    deployment_id: str
    version: str
    deployed_at: datetime
    status: DeploymentStatus
    source_reference: str


class RecentDeploymentsOutput(ToolOutput):
    service_id: uuid.UUID
    service_name: str
    observed_at: datetime
    deployments: tuple[Deployment, ...]


class RestartTestServiceOutput(ToolOutput):
    operation_id: str
    service_id: uuid.UUID
    status: Literal["completed"]
    accepted_at: datetime
    replayed: bool
