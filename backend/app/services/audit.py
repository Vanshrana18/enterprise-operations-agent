"""Audit trail recording (FR-13).

Audit events are written in the same transaction as the change they describe,
so a committed change always has its audit record and vice versa.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.core.request_context import get_correlation_id
from app.domain.enums import ActorType
from app.persistence.models import AuditEvent
from app.services.auth import Actor


def record_user_event(
    session: Session,
    actor: Actor,
    *,
    event_type: str,
    resource_type: str,
    resource_id: str,
    metadata: dict[str, Any] | None = None,
) -> AuditEvent:
    """Stage an audit event for a user action. The caller owns the transaction.

    ``metadata`` must contain identifiers and classifications only — never secrets
    or free-text user content.
    """
    event = AuditEvent(
        tenant_id=actor.tenant_id,
        actor_type=ActorType.USER,
        actor_id=str(actor.user_id),
        event_type=event_type,
        resource_type=resource_type,
        resource_id=resource_id,
        correlation_id=get_correlation_id(),
        event_metadata=metadata or {},
    )
    session.add(event)
    return event
