"""HTTP middleware: correlation IDs, request logging and last-resort error handling."""

from __future__ import annotations

import json
import logging
import time

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.errors import error_envelope
from app.core.request_context import (
    CORRELATION_HEADER,
    accept_or_generate,
    set_correlation_id,
)

logger = logging.getLogger("app.request")


class RequestContextMiddleware:
    """Assign a correlation ID to every request, echo it in the response and log the request.

    This is pure ASGI middleware, so the correlation-ID context variable is visible to
    exception handlers and endpoint code. It is also the last-resort handler for
    unexpected exceptions: it logs the stack trace server-side and returns a generic
    500 envelope, so internal details never reach the client.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        header_name = CORRELATION_HEADER.lower().encode("latin-1")
        incoming = None
        for name, value in scope.get("headers", []):
            if name == header_name:
                incoming = value.decode("latin-1")
                break
        correlation_id = accept_or_generate(incoming)
        set_correlation_id(correlation_id)

        started = time.perf_counter()
        status_code = 500
        response_started = False

        async def send_wrapper(message: Message) -> None:
            nonlocal status_code, response_started
            if message["type"] == "http.response.start":
                response_started = True
                status_code = message["status"]
                headers = list(message.get("headers", []))
                headers.append((header_name, correlation_id.encode("latin-1")))
                message["headers"] = headers
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        except Exception:
            logger.exception("unhandled_exception")
            if response_started:
                raise
            body = json.dumps(
                error_envelope("internal_error", "An unexpected error occurred.")
            ).encode("utf-8")
            await send_wrapper(
                {
                    "type": "http.response.start",
                    "status": 500,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(body)).encode("latin-1")),
                    ],
                }
            )
            await send_wrapper({"type": "http.response.body", "body": body})
        finally:
            logger.info(
                "http_request",
                extra={
                    "method": scope.get("method"),
                    # Path only: query strings may contain user data.
                    "path": scope.get("path"),
                    "status_code": status_code,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 2),
                },
            )
