"""Unversioned operational probes."""

from __future__ import annotations

import logging
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app import __version__
from app.api.deps import DbSession
from app.core.errors import ServiceUnavailableError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/health", tags=["health"])


class LivenessResponse(BaseModel):
    status: Literal["ok"]
    version: str


class ReadinessResponse(BaseModel):
    status: Literal["ready"]
    database: Literal["ok"]
    pgvector: str


@router.get("/live", response_model=LivenessResponse)
def live() -> LivenessResponse:
    """The process is running. Does not touch dependencies."""
    return LivenessResponse(status="ok", version=__version__)


@router.get("/ready", response_model=ReadinessResponse)
def ready(db: DbSession) -> ReadinessResponse:
    """The service can handle traffic: database reachable and pgvector installed."""
    try:
        db.execute(text("SELECT 1"))
        pgvector_version = db.scalar(
            text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
        )
    except SQLAlchemyError as exc:
        logger.warning("readiness_database_unavailable", extra={"error_type": type(exc).__name__})
        raise ServiceUnavailableError("Database is not reachable.") from exc
    if pgvector_version is None:
        raise ServiceUnavailableError("pgvector extension is not installed; run migrations.")
    return ReadinessResponse(status="ready", database="ok", pgvector=str(pgvector_version))
