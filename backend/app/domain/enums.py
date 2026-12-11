"""Controlled vocabularies for the incident domain.

Values are stored as text with CHECK constraints in PostgreSQL. Changing a value
requires a migration.
"""

from __future__ import annotations

from enum import StrEnum


class Environment(StrEnum):
    DEVELOPMENT = "development"
    TEST = "test"
    STAGING = "staging"
    PRODUCTION = "production"


class Criticality(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Severity(StrEnum):
    """Incident severity; ``sev1`` is the most severe."""

    SEV1 = "sev1"
    SEV2 = "sev2"
    SEV3 = "sev3"
    SEV4 = "sev4"


class IncidentStatus(StrEnum):
    """Provisional incident lifecycle (see docs/10-engineering/SPEC_REVIEW.md, M-5).

    Only ``open`` is produced by the current implementation. Transition rules are
    introduced with the investigation workflow and approval stages.
    """

    OPEN = "open"
    INVESTIGATING = "investigating"
    AWAITING_APPROVAL = "awaiting_approval"
    REMEDIATING = "remediating"
    VERIFYING = "verifying"
    RESOLVED = "resolved"
    UNRESOLVED = "unresolved"
    CLOSED = "closed"


class UserStatus(StrEnum):
    ACTIVE = "active"
    DISABLED = "disabled"


class ActorType(StrEnum):
    """Who performed an audited operation."""

    USER = "user"
    AGENT = "agent"
    SYSTEM = "system"
