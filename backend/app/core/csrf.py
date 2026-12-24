from __future__ import annotations

from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from app.modules.auth.crypto import constant_time_equals

UNSAFE_METHODS: frozenset[str] = frozenset({"POST", "PUT", "PATCH", "DELETE"})
CSRF_EXEMPT_PATHS: frozenset[str] = frozenset(
    {"/api/auth/register", "/api/auth/login", "/api/auth/demo-login"}
)


class CsrfProtectionMiddleware(BaseHTTPMiddleware):
    """Double-submit cookie CSRF defense for cookie-authenticated unsafe requests."""

    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if request.method not in UNSAFE_METHODS or request.url.path in CSRF_EXEMPT_PATHS:
            return await call_next(request)

        cookie_token = request.cookies.get("fg_csrf", "")
        header_token = request.headers.get("X-CSRF-Token", "")
        if (
            not cookie_token
            or not header_token
            or not constant_time_equals(cookie_token, header_token)
        ):
            return JSONResponse(
                status_code=403,
                content={
                    "error": {
                        "code": "CSRF_VALIDATION_FAILED",
                        "message": "Missing or invalid CSRF protection token",
                        "details": {},
                    }
                },
            )
        return await call_next(request)
