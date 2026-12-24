from __future__ import annotations

import uuid
from collections.abc import AsyncIterator, Callable, Coroutine
from dataclasses import dataclass
from typing import Any

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import ForbiddenError, UnauthorizedError
from app.db.models import RevokedAccessTokenModel, UserModel
from app.modules.auth.cookies import ACCESS_COOKIE
from app.modules.auth.crypto import TokenService
from app.modules.rbac.constants import AccountStatus, PermissionCode, RoleCode
from app.modules.rbac.policy import RbacPolicy
from app.ports.clock import ClockProvider


@dataclass(frozen=True, slots=True)
class RequestContext:
    ip_address: str
    user_agent: str
    request_id: str


@dataclass(frozen=True, slots=True)
class AuthenticatedActor:
    user: UserModel
    role: RoleCode
    jti: uuid.UUID
    exp_ts: int


async def get_db(request: Request) -> AsyncIterator[AsyncSession]:
    factory = request.app.state.session_factory
    async with factory() as session:
        yield session


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_clock(request: Request) -> ClockProvider:
    return request.app.state.clock


def get_request_context(request: Request) -> RequestContext:
    ip = request.client.host if request.client else "127.0.0.1"
    ua = request.headers.get("User-Agent", "unknown")[:255]
    req_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    return RequestContext(ip_address=ip, user_agent=ua, request_id=req_id)


async def get_current_actor(
    request: Request,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
    clock: ClockProvider = Depends(get_clock),
) -> AuthenticatedActor:
    raw_token = request.cookies.get(ACCESS_COOKIE)
    if not raw_token:
        raise UnauthorizedError("Authentication required", code="NOT_AUTHENTICATED")

    token_service = TokenService(settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
    try:
        claims = token_service.decode_access_token(raw_token, now=clock.now())
    except ValueError as exc:
        raise UnauthorizedError("Invalid or expired session token", code=str(exc)) from exc

    revoked = await db.scalar(
        select(RevokedAccessTokenModel.jti).where(RevokedAccessTokenModel.jti == claims.jti)
    )
    if revoked is not None:
        raise UnauthorizedError("Session token has been revoked", code="TOKEN_REVOKED")

    user = await db.scalar(select(UserModel).where(UserModel.id == claims.sub))
    if user is None:
        raise UnauthorizedError("Account no longer exists", code="ACCOUNT_NOT_FOUND")

    status = AccountStatus(user.status)
    if not RbacPolicy.is_account_active(status):
        raise UnauthorizedError("Account is locked or disabled", code="ACCOUNT_INACTIVE")

    return AuthenticatedActor(
        user=user,
        role=RoleCode(user.role.code),
        jti=claims.jti,
        exp_ts=int(claims.exp.timestamp()),
    )


def require_permission(
    permission: PermissionCode,
) -> Callable[..., Coroutine[Any, Any, AuthenticatedActor]]:
    async def dependency(
        actor: AuthenticatedActor = Depends(get_current_actor),
    ) -> AuthenticatedActor:
        if not RbacPolicy.has_permission(actor.role, permission):
            raise ForbiddenError(
                f"Missing required permission: {permission.value}",
                code="PERMISSION_DENIED",
            )
        return actor

    return dependency
