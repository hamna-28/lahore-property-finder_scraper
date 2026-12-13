"""Application middleware package."""

import logging
import time
from uuid import uuid4

from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("app.middleware")

SECURITY_HEADERS = (
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    (b"referrer-policy", b"strict-origin-when-cross-origin"),
)


class RequestMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = uuid4().hex
        state = scope.setdefault("state", {})
        state["request_id"] = request_id
        started_at = time.perf_counter()
        status_code = None
        logged = False

        async def send_with_middleware(message: Message) -> None:
            nonlocal status_code, logged

            if message["type"] == "http.response.start":
                status_code = message["status"]
                headers = [
                    (name, value)
                    for name, value in message.get("headers", [])
                    if name.lower() != b"x-request-id"
                ]
                existing_headers = {name.lower() for name, _ in headers}
                headers.append((b"x-request-id", request_id.encode("ascii")))
                for name, value in SECURITY_HEADERS:
                    if name not in existing_headers:
                        headers.append((name, value))
                message = {**message, "headers": headers}

            await send(message)

            if (
                message["type"] == "http.response.body"
                and not message.get("more_body", False)
                and not logged
            ):
                logger.info(
                    "HTTP request completed",
                    extra={
                        "request_id": request_id,
                        "method": scope["method"],
                        "path": scope["path"],
                        "status_code": status_code,
                        "duration_ms": round((time.perf_counter() - started_at) * 1000, 2),
                    },
                )
                logged = True

        try:
            await self.app(scope, receive, send_with_middleware)
        except Exception:
            if not logged:
                logger.exception(
                    "HTTP request failed",
                    extra={
                        "request_id": request_id,
                        "method": scope["method"],
                        "path": scope["path"],
                        "status_code": status_code or 500,
                        "duration_ms": round((time.perf_counter() - started_at) * 1000, 2),
                    },
                )
            raise
