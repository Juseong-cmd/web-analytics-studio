"""Low-cardinality operational signals for the deployment platform."""

import json
import logging
from datetime import UTC, datetime
from threading import Lock
from time import monotonic, perf_counter
from typing import Literal

from fastapi import Response
from pydantic import BaseModel

LOGGER = logging.getLogger("uvicorn.error.operations")


class Readiness(BaseModel):
    status: Literal["ready", "unavailable"]


def add_readiness(app, documents, uploads):
    checks = []
    if documents is not None:
        checks.append(("documents", documents.probe))
    if uploads is not None:
        checks.append(("uploads", uploads.probe))

    lock = Lock()
    next_check = 0.0
    status: Literal["ready", "unavailable"] = "unavailable" if checks else "ready"

    @app.get("/api/ready", operation_id="getReadiness", responses={503: {"model": Readiness}})
    def readiness(response: Response) -> Readiness:
        nonlocal next_check, status
        response.headers["Cache-Control"] = "no-store"
        if monotonic() >= next_check and lock.acquire(blocking=False):
            try:
                if monotonic() >= next_check:
                    failed = False
                    for component, check in checks:
                        try:
                            check()
                        except Exception as error:
                            LOGGER.warning(json.dumps({
                                "event": "readiness_failed", "component": component, "error_type": type(error).__name__,
                                "at": datetime.now(UTC).isoformat(),
                            }, separators=(",", ":")))
                            failed = True
                    status = "unavailable" if failed else "ready"
                    next_check = monotonic() + 3
            finally:
                lock.release()
        if status == "unavailable":
            response.status_code = 503
        return Readiness(status=status)


class OperationsLog:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not scope["path"].startswith("/api/"):
            await self.app(scope, receive, send)
            return
        started = perf_counter()
        status = 500

        async def forward(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, forward)
        finally:
            route = getattr(scope.get("route"), "operation_id", None) or "unmatched"
            LOGGER.log(logging.WARNING if status >= 500 else logging.INFO, json.dumps({
                "event": "request_finished", "operation": route, "status": status,
                "at": datetime.now(UTC).isoformat(),
                "duration_ms": round((perf_counter() - started) * 1000, 3),
            }, separators=(",", ":")))
