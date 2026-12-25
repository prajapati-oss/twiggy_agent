import json
from contextvars import ContextVar
from typing import Optional
from fastapi import HTTPException
from starlette.types import ASGIApp, Receive, Scope, Send

from app.database.session import SessionLocal
from app.services.auth_service import get_user_or_401

_current_mcp_user_id: ContextVar[Optional[str]] = ContextVar("current_mcp_user_id", default=None)


def get_current_mcp_user_id() -> str:
    user_id = _current_mcp_user_id.get()
    if not user_id:
        raise PermissionError("Unauthenticated MCP request: missing user context.")
    return user_id


class MCPBearerAuthMiddleware:
    """ASGI middleware enforcing Bearer token authentication on /mcp."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
        auth_header = headers.get("authorization", "")
        if not auth_header.lower().startswith("bearer "):
            await self._send_401(send, "Missing or invalid Authorization Bearer token.")
            return

        token = auth_header[7:].strip()
        if not token:
            await self._send_401(send, "Empty Bearer token.")
            return

        try:
            with SessionLocal() as db:
                user = get_user_or_401(db, token)
                user_id = user.id
        except HTTPException as exc:
            await self._send_401(send, str(exc.detail))
            return

        ctx_token = _current_mcp_user_id.set(user_id)
        try:
            await self.app(scope, receive, send)
        finally:
            _current_mcp_user_id.reset(ctx_token)

    @staticmethod
    async def _send_401(send: Send, detail: str) -> None:
        body = json.dumps({"detail": detail}).encode("utf-8")
        await send(
            {
                "type": "http.response.start",
                "status": 401,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode("ascii")),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})
