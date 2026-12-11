from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import Field

from app.domain.enums import ActorType, IncidentStatus, Severity
from app.domain.limits import INCIDENT_DESCRIPTION_MAX, INCIDENT_TITLE_MAX
from app.schemas.common import Response, StrictRequest


class IncidentCreate(StrictRequest):
    """Incident intake (FR-01). The incident description is untrusted user text."""

    title: str = Field(min_length=1, max_length=INCIDENT_TITLE_MAX)
    description: str = Field(min_length=1, max_length=INCIDENT_DESCRIPTION_MAX)
    service_id: uuid.UUID
    severity: Severity


class ServiceSummary(Response):
    id: uuid.UUID
    name: str
    environment: str


class IncidentRead(Response):
    id: uuid.UUID
    title: str
    description: str
    severity: Severity
    status: IncidentStatus
    service: ServiceSummary
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime


class TimelineEvent(Response):
    id: uuid.UUID
    occurred_at: datetime
    actor_type: ActorType
    actor_id: str
    event_type: str
    correlation_id: str | None
    event_metadata: dict[str, Any] = Field(serialization_alias="metadata")
