"""Input schemas for the initial operational tools.

These models are the validation boundary for arguments proposed by a model.
All of them forbid unknown fields, use strict types (no silent coercion from
model-generated strings) and bound every range, limit and list length.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Annotated, Self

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
