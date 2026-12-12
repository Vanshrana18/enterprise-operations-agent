"""Run a diagnostic tool through the real tool gateway (development only).

Every call goes through the full gateway pipeline (allowlist, permission check,
validation, tenant-scoped target resolution, timeout, redaction) and is written
to ``audit_events``. Users are resolved in the ``dev-seed`` tenant.

Examples (from ``backend/``)::

    uv run python -m app.devtools.diagnose get_service_health --service orders-web
    uv run python -m app.devtools.diagnose query_service_logs --service orders-web --minutes 30
    uv run python -m app.devtools.diagnose get_resource_metrics --resource orders-web-app \\
        --metrics memory.utilization http.error_rate --minutes 60
    uv run python -m app.devtools.diagnose get_recent_deployments --service orders-web
    uv run python -m app.devtools.diagnose get_service_health --service orders-web --user carol
    uv run python -m app.devtools.diagnose restart_test_service --args "{}"   # denied
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.devtools.seed import SEED_TENANT_SLUG
from app.persistence.db import build_engine
from app.persistence.models import Service, Tenant, User
from app.services.auth import actor_for_user
from app.services.diagnostics import build_tool_gateway


def _build_arguments(session: Session, tenant: Tenant, ns: argparse.Namespace) -> dict[str, Any]:
    if ns.args is not None:
        parsed = json.loads(ns.args)
        if not isinstance(parsed, dict):
            raise SystemExit("--args must be a JSON object")
        return parsed

    arguments: dict[str, Any] = {}
    if ns.service:
        service_id = session.scalar(
            select(Service.id).where(Service.tenant_id == tenant.id, Service.name == ns.service)
        )
        if service_id is None:
            raise SystemExit(f"Unknown service '{ns.service}' in tenant '{SEED_TENANT_SLUG}'")
        arguments["service_id"] = str(service_id)
    if ns.resource:
        arguments["resource_id"] = ns.resource
    if ns.metrics:
        arguments["metric_names"] = ns.metrics
    if ns.tool in {"query_service_logs", "get_resource_metrics"}:
        end = datetime.now(UTC)
        arguments["time_range"] = {
            "start": (end - timedelta(minutes=ns.minutes)).isoformat(),
            "end": end.isoformat(),
        }
    if ns.min_severity:
        arguments["min_severity"] = ns.min_severity
    if ns.limit is not None:
        arguments["limit"] = ns.limit
    return arguments


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Invoke a diagnostic tool via the tool gateway.")
    parser.add_argument("tool", help="tool name from the allowlisted catalogue")
    parser.add_argument("--user", default="alice", help="dev-seed username (default: alice)")
    parser.add_argument("--service", help="service name, e.g. orders-web")
    parser.add_argument("--resource", help="resource id, e.g. orders-web-app")
    parser.add_argument("--metrics", nargs="+", help="metric names")
    parser.add_argument("--minutes", type=int, default=30, help="look-back window in minutes")
    parser.add_argument("--min-severity", choices=["debug", "info", "warning", "error", "critical"])
    parser.add_argument("--limit", type=int)
    parser.add_argument("--args", help="raw JSON arguments (bypasses the convenience flags)")
    ns = parser.parse_args(argv)

    settings = get_settings()
    if settings.app_env == "production":
        print("Refusing to run: APP_ENV=production.", file=sys.stderr)
        return 2

    engine = build_engine(settings)
    try:
        with Session(engine) as session:
            tenant = session.scalar(select(Tenant).where(Tenant.slug == SEED_TENANT_SLUG))
            if tenant is None:
                print("Seed tenant not found; run: python -m app.devtools.seed", file=sys.stderr)
                return 1
            user = session.scalar(
                select(User).where(User.tenant_id == tenant.id, User.username == ns.user)
            )
            if user is None:
                print(f"Unknown dev-seed user '{ns.user}'.", file=sys.stderr)
                return 1
            actor = actor_for_user(user)
            arguments = _build_arguments(session, tenant, ns)
            session.commit()  # end the read transaction; the gateway audits in its own commits

            result = build_tool_gateway(session).invoke(actor, ns.tool, arguments)
    finally:
        engine.dispose()

    report = {
        "invocation_id": str(result.invocation_id),
        "tool": result.tool_name,
        "outcome": result.outcome.value,
        "error_code": result.error_code,
        "error_message": result.error_message,
        "duration_ms": result.duration_ms,
        "output": result.output.model_dump(mode="json") if result.output else None,
    }
    print(json.dumps(report, indent=2))
    return 0 if result.succeeded else 1


if __name__ == "__main__":
    raise SystemExit(main())
