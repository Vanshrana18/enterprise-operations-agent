"""Unit tests for deterministic role-based permissions (deny by default)."""

from __future__ import annotations

from app.domain.permissions import Permission, Role, permissions_for


def test_unknown_roles_grant_nothing() -> None:
    assert permissions_for(["superuser", "admin", ""]) == frozenset()


def test_empty_roles_grant_nothing() -> None:
    assert permissions_for([]) == frozenset()


def test_operations_engineer_can_create_and_remediate() -> None:
    perms = permissions_for([Role.OPERATIONS_ENGINEER])
    assert Permission.INCIDENT_CREATE in perms
    assert Permission.INCIDENT_READ in perms
    assert Permission.SERVICE_READ in perms
    assert Permission.DIAGNOSTICS_READ in perms
    assert Permission.REMEDIATION_EXECUTE in perms


def test_auditor_is_read_only() -> None:
    perms = permissions_for([Role.AUDITOR])
    assert perms == frozenset({Permission.INCIDENT_READ, Permission.SERVICE_READ})
    assert Permission.INCIDENT_CREATE not in perms
    assert Permission.REMEDIATION_EXECUTE not in perms


def test_incident_commander_cannot_execute_remediation() -> None:
    perms = permissions_for([Role.INCIDENT_COMMANDER])
    assert Permission.INCIDENT_CREATE in perms
    assert Permission.REMEDIATION_EXECUTE not in perms
