"""Enforce API request limits before loading JSON into memory."""

from starlette.responses import JSONResponse

MAX_JSON_BYTES = 2 * 1024 * 1024


class LimitJsonRequests:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if (scope["type"] != "http" or scope["method"] not in {"POST", "PUT"}
                or scope["path"] == "/api/v1/datasets/upload"):
            await self.app(scope, receive, send)
            return

        chunks = []
        size = 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            size += len(chunk)
            if size > MAX_JSON_BYTES:
                response = JSONResponse({"detail": "JSON request exceeds 2 MiB"}, status_code=413)
                await response(scope, receive, send)
                return
            if chunk:
                chunks.append(chunk)
            if not message.get("more_body", False):
                break

        body = b"".join(chunks)

        async def replay():
            nonlocal body
            if body is not None:
                first, body = body, None
                return {"type": "http.request", "body": first, "more_body": False}
            return await receive()

        await self.app(scope, replay, send)
