"""Wiring for diagnostic tool access: the gateway with its database-backed collaborators."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.services.audit import DbAuditSink
from app.services.service_catalog import DbServiceDirectory
from app.simulation import get_simulated_environment
from app.tools.adapter import OperationsAdapter
from app.tools.gateway import DEFAULT_MAX_INVOCATIONS, ToolGateway


def build_tool_gateway(
    session: Session,
    *,
    adapter: OperationsAdapter | None = None,
    max_invocations: int = DEFAULT_MAX_INVOCATIONS,
) -> ToolGateway:
    """Create a gateway for one workflow run (the invocation budget is per instance)."""
    return ToolGateway(
        adapter=adapter or get_simulated_environment(),
        directory=DbServiceDirectory(session),
        audit=DbAuditSink(session),
        max_invocations=max_invocations,
    )
