"""Role-based permissions (deny by default).

Authorization is deterministic application logic (ADR-002). A model or agent can
never add a permission: the mapping below is code, reviewed and tested.
Only permissions that are enforced somewhere in the codebase are defined here;
new ones are added together with the feature that checks them.
"""

from __future__ import annotations

from collections.abc import Iterable
from enum import StrEnum
from types import MappingProxyType


class Role(StrEnum):
    """Roles from PRD §4."""

    OPERATIONS_ENGINEER = "operations_engineer"
    INCIDENT_COMMANDER = "incident_commander"
    PLATFORM_ADMIN = "platform_admin"
    AUDITOR = "auditor"


class Permission(StrEnum):
    INCIDENT_CREATE = "incident:create"
    INCIDENT_READ = "incident:read"
    SERVICE_READ = "service:read"
    # Consumed by the tool catalogue (app.tools.catalogue); enforced by the tool gateway.
    DIAGNOSTICS_READ = "diagnostics:read"
    REMEDIATION_EXECUTE = "remediation:execute"


ROLE_PERMISSIONS: MappingProxyType[Role, frozenset[Permission]] = MappingProxyType(
    {
        Role.OPERATIONS_ENGINEER: frozenset(
            {
                Permission.INCIDENT_CREATE,
                Permission.INCIDENT_READ,
                Permission.SERVICE_READ,
                Permission.DIAGNOSTICS_READ,
                Permission.REMEDIATION_EXECUTE,
            }
        ),
        Role.INCIDENT_COMMANDER: frozenset(
            {
                Permission.INCIDENT_CREATE,
                Permission.INCIDENT_READ,
                Permission.SERVICE_READ,
                Permission.DIAGNOSTICS_READ,
            }
        ),
        Role.PLATFORM_ADMIN: frozenset({Permission.INCIDENT_READ, Permission.SERVICE_READ}),
        Role.AUDITOR: frozenset({Permission.INCIDENT_READ, Permission.SERVICE_READ}),
    }
)


def permissions_for(role_names: Iterable[str]) -> frozenset[Permission]:
    """Resolve role names to permissions. Unknown role names grant nothing."""
    granted: set[Permission] = set()
    for name in role_names:
        try:
            role = Role(name)
        except ValueError:
            continue
        granted |= ROLE_PERMISSIONS[role]
    return frozenset(granted)
