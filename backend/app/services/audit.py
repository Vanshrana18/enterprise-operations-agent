"""Audit trail recording (FR-13).

Audit events are written in the same transaction as the change they describe,
so a committed change always has its audit record and vice versa.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.request_context import get_correlation_id
from app.domain.actor import Actor
from app.domain.enums import ActorType
from app.persistence.models import AuditEvent

TOOL_INVOCATION_RESOURCE = "tool_invocation"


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


class DbAuditSink:
    """Persists tool-gateway audit events.

    Each invocation is committed immediately so denials and failures are durable even
    if the calling workflow later aborts. Callers must not hold unrelated uncommitted
    changes in the same session.
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    def record_tool_invocation(
        self, actor: Actor, *, invocation_id: uuid.UUID, metadata: dict[str, Any]
    ) -> None:
        try:
            record_user_event(
                self._session,
                actor,
                event_type="tool.invoked",
                resource_type=TOOL_INVOCATION_RESOURCE,
                resource_id=str(invocation_id),
                metadata=metadata,
            )
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
