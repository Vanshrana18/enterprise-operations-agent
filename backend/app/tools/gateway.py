"""Tool gateway: the security boundary between model-proposed tool calls and operations.

Every call goes through the same fixed pipeline, in this order:

1. invocation budget         (bounded loops / cost abuse)
2. allowlist lookup          (unknown tools denied)
3. permission check          (actor must hold the tool's permission)
4. side-effect gate          (state-changing tools denied until approvals exist)
5. strict argument validation
6. tenant-scoped target resolution (unknown or foreign targets rejected identically)
7. execution with a timeout  (in a worker thread; adapter never sees the DB or actor)
8. output redaction          (secrets masked before anything reaches a model or trace)
9. audit                     (every outcome, including denials; fail closed)

The gateway never raises for expected failures. It returns a
:class:`ToolInvocationResult` whose ``outcome`` lets callers distinguish a tool
*failure* from a negative diagnostic *result* (SYSTEM_ARCHITECTURE.md §7).
"""

from __future__ import annotations

import logging
import re
import time
import uuid
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeoutError
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol

from app.core.redaction import redact_structure
from app.domain.actor import Actor
from app.tools.adapter import AdapterError, OperationsAdapter, ServiceRef, UnsupportedMetricError
from app.tools.catalogue import (
    TOOL_CATALOGUE,
    SideEffect,
    ToolArgumentError,
    ToolSpec,
    UnknownToolError,
    get_tool_spec,
    validate_tool_arguments,
)
from app.tools.contracts import (
    GetRecentDeploymentsInput,
    GetResourceMetricsInput,
    GetServiceHealthInput,
    QueryServiceLogsInput,
    ToolInput,
    ToolOutput,
)

logger = logging.getLogger(__name__)

DEFAULT_MAX_INVOCATIONS = 50
_VALID_TOOL_NAME = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_EXECUTOR = ThreadPoolExecutor(max_workers=8, thread_name_prefix="tool-gateway")


class ToolOutcome(StrEnum):
    SUCCEEDED = "succeeded"
    DENIED = "denied"  # policy: unknown tool, missing permission, approval required, budget
    REJECTED = "rejected"  # input: invalid arguments, unknown target, unsupported metric
    FAILED = "failed"  # the tool or its backend failed; says nothing about the system
    TIMED_OUT = "timed_out"


@dataclass(frozen=True, slots=True)
class ToolInvocationResult:
    invocation_id: uuid.UUID
    tool_name: str
    outcome: ToolOutcome
    output: ToolOutput | None = None
    error_code: str | None = None
    error_message: str | None = None
    duration_ms: float = 0.0

    @property
    def succeeded(self) -> bool:
        return self.outcome is ToolOutcome.SUCCEEDED


class ServiceDirectory(Protocol):
    """Tenant-scoped lookup of tool targets. Returns ``None`` when not visible to the actor."""

    def find_service(self, actor: Actor, service_id: uuid.UUID) -> ServiceRef | None: ...

    def find_service_for_resource(self, actor: Actor, resource_id: str) -> ServiceRef | None: ...


class ToolAuditSink(Protocol):
    def record_tool_invocation(
        self, actor: Actor, *, invocation_id: uuid.UUID, metadata: dict[str, Any]
    ) -> None: ...


Handler = Callable[[ServiceRef, ToolInput], ToolOutput]


class ToolGateway:
    """Validated, authorized, audited access to operational tools for one workflow run."""

    def __init__(
        self,
        *,
        adapter: OperationsAdapter,
        directory: ServiceDirectory,
        audit: ToolAuditSink,
        max_invocations: int = DEFAULT_MAX_INVOCATIONS,
        timeout_for: Callable[[ToolSpec], float] | None = None,
    ) -> None:
        if max_invocations < 1:
            raise ValueError("max_invocations must be at least 1")
        self._directory = directory
        self._audit = audit
        self._max_invocations = max_invocations
        self._invocations = 0
        self._timeout_for = timeout_for or (lambda spec: spec.timeout_seconds)
        self._handlers: dict[str, Handler] = {
            "get_service_health": lambda svc, args: adapter.service_health(svc),
            "query_service_logs": lambda svc, args: adapter.service_logs(
                svc, _expect(args, QueryServiceLogsInput)
            ),
            "get_resource_metrics": lambda svc, args: adapter.resource_metrics(
                svc, _expect(args, GetResourceMetricsInput)
            ),
            "get_recent_deployments": lambda svc, args: adapter.recent_deployments(
                svc, _expect(args, GetRecentDeploymentsInput)
            ),
        }
        missing = {
            name
            for name, spec in TOOL_CATALOGUE.items()
            if spec.side_effect is SideEffect.READ_ONLY and name not in self._handlers
        }
        if missing:
            raise RuntimeError(f"No gateway handler for read-only tools: {sorted(missing)}")

    @property
    def remaining_invocations(self) -> int:
        return self._max_invocations - self._invocations

    def invoke(
        self, actor: Actor, tool_name: str, arguments: Mapping[str, Any]
    ) -> ToolInvocationResult:
        invocation_id = uuid.uuid4()
        started = time.perf_counter()
        safe_name = tool_name if _VALID_TOOL_NAME.fullmatch(tool_name) else "<invalid>"
        metadata: dict[str, Any] = {"tool": safe_name}

        try:
            result = self._run(
                actor,
                tool_name,
                arguments,
                invocation_id=invocation_id,
                safe_name=safe_name,
                metadata=metadata,
            )
        except Exception:
            logger.exception("tool_gateway_unexpected_error", extra={"tool": safe_name})
            result = _result(
                invocation_id,
                safe_name,
                ToolOutcome.FAILED,
                "internal_error",
                "The tool invocation failed unexpectedly.",
            )

        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        metadata.update(
            outcome=result.outcome.value, error_code=result.error_code, duration_ms=duration_ms
        )
        try:
            self._audit.record_tool_invocation(
                actor, invocation_id=invocation_id, metadata=metadata
            )
        except Exception:
            # Fail closed: an unaudited observation is never handed back to the caller.
            logger.exception("tool_audit_failed", extra={"tool": safe_name})
            return _result(
                invocation_id,
                safe_name,
                ToolOutcome.FAILED,
                "audit_unavailable",
                "The invocation could not be audited; its result was discarded.",
                duration_ms=duration_ms,
            )

        logger.info(
            "tool_invocation",
            extra={
                "tool": safe_name,
                "outcome": result.outcome.value,
                "error_code": result.error_code,
                "duration_ms": duration_ms,
            },
        )
        return ToolInvocationResult(
            invocation_id=result.invocation_id,
            tool_name=result.tool_name,
            outcome=result.outcome,
            output=result.output,
            error_code=result.error_code,
            error_message=result.error_message,
            duration_ms=duration_ms,
        )

    # ------------------------------------------------------------------ pipeline

    def _run(  # noqa: PLR0911 - linear security pipeline with one early return per gate
        self,
        actor: Actor,
        tool_name: str,
        arguments: Mapping[str, Any],
        *,
        invocation_id: uuid.UUID,
        safe_name: str,
        metadata: dict[str, Any],
    ) -> ToolInvocationResult:
        def fail(outcome: ToolOutcome, code: str, message: str) -> ToolInvocationResult:
            return _result(invocation_id, safe_name, outcome, code, message)

        # 1. Budget: counts every attempt, including denied ones, so loops are bounded.
        if self._invocations >= self._max_invocations:
            return fail(
                ToolOutcome.DENIED,
                "invocation_budget_exhausted",
                f"Tool invocation budget of {self._max_invocations} exhausted.",
            )
        self._invocations += 1

        # 2. Allowlist.
        try:
            spec = get_tool_spec(tool_name)
        except UnknownToolError:
            return fail(ToolOutcome.DENIED, "unknown_tool", "Tool is not in the allowlist.")
        metadata["side_effect"] = spec.side_effect.value

        # 3. Permission.
        if not actor.has(spec.required_permission):
            return fail(
                ToolOutcome.DENIED,
                "permission_denied",
                f"Missing permission: {spec.required_permission.value}",
            )

        # 4. Side-effect gate. Approval binding, policy evaluation and the execution
        #    ledger arrive in Stage 4; until then no state-changing tool can run here.
        if spec.side_effect is not SideEffect.READ_ONLY:
            return fail(
                ToolOutcome.DENIED,
                "approval_required",
                "State-changing tools require an approved action request.",
            )

        # 5. Arguments. Only error locations/types are kept: raw values may be hostile.
        try:
            args = validate_tool_arguments(spec.name, arguments)
        except ToolArgumentError as exc:
            metadata["argument_errors"] = [
                {"loc": err["loc"], "type": err["type"]} for err in exc.errors
            ]
            return fail(
                ToolOutcome.REJECTED, "invalid_arguments", "Tool arguments failed validation."
            )
        metadata["arguments"] = args.model_dump(mode="json")

        # 6. Target resolution, scoped to the actor's tenant.
        target = self._resolve_target(actor, args)
        if target is None:
            return fail(ToolOutcome.REJECTED, "unknown_target", "Target not found.")
        metadata["target_service_id"] = str(target.id)

        # 7. Execution with a timeout. A timed-out worker cannot be force-stopped in
        #    Python; adapters must therefore be read-only and bounded themselves.
        handler = self._handlers[spec.name]
        future = _EXECUTOR.submit(handler, target, args)
        try:
            output = future.result(timeout=self._timeout_for(spec))
        except FutureTimeoutError:
            future.cancel()
            return fail(ToolOutcome.TIMED_OUT, "tool_timeout", "The tool did not respond in time.")
        except UnsupportedMetricError as exc:
            return fail(ToolOutcome.REJECTED, exc.code, str(exc))
        except AdapterError as exc:
            return fail(ToolOutcome.FAILED, exc.code, str(exc))

        # 8. Redaction.
        output, redactions = _redact_output(output)
        metadata["redactions"] = redactions

        return ToolInvocationResult(
            invocation_id=invocation_id,
            tool_name=spec.name,
            outcome=ToolOutcome.SUCCEEDED,
            output=output,
        )

    def _resolve_target(self, actor: Actor, args: ToolInput) -> ServiceRef | None:
        if isinstance(args, GetResourceMetricsInput):
            return self._directory.find_service_for_resource(actor, args.resource_id)
        if isinstance(
            args, GetServiceHealthInput | QueryServiceLogsInput | GetRecentDeploymentsInput
        ):
            return self._directory.find_service(actor, args.service_id)
        return None  # deny by default for any input type without a resolution rule


def _expect[T: ToolInput](args: ToolInput, model: type[T]) -> T:
    if not isinstance(args, model):
        raise TypeError(f"expected {model.__name__}, got {type(args).__name__}")
    return args


def _redact_output(output: ToolOutput) -> tuple[ToolOutput, int]:
    data, count = redact_structure(output.model_dump(mode="json"))
    if count == 0:
        return output, 0
    return type(output).model_validate(data), count


def _result(
    invocation_id: uuid.UUID,
    tool_name: str,
    outcome: ToolOutcome,
    code: str,
    message: str,
    *,
    duration_ms: float = 0.0,
) -> ToolInvocationResult:
    return ToolInvocationResult(
        invocation_id=invocation_id,
        tool_name=tool_name,
        outcome=outcome,
        error_code=code,
        error_message=message,
        duration_ms=duration_ms,
    )
