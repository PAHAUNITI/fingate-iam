from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.rbac.constants import PermissionCode
from app.modules.rbac.dependencies import (
    AuthenticatedActor,
    RequestContext,
    get_app_settings,
    get_clock,
    get_db,
    get_request_context,
    require_permission,
)
from app.modules.sessions.schemas import RevokeResultResponse
from app.modules.sessions.service import SessionManagementService
from app.modules.users.schemas import (
    AdminUserResponse,
    UpdateUserRoleRequest,
    UpdateUserStatusRequest,
)
from app.modules.users.service import UserGovernanceService
from app.ports.clock import ClockProvider

router = APIRouter(prefix="/api/admin/users", tags=["admin-users"])


def _users_service(
    settings: Settings = Depends(get_app_settings),
    clock: ClockProvider = Depends(get_clock),
) -> UserGovernanceService:
    return UserGovernanceService(settings=settings, clock=clock)


@router.get("", response_model=list[AdminUserResponse])
async def list_users(
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _actor: AuthenticatedActor = Depends(require_permission(PermissionCode.USERS_READ)),
    db: AsyncSession = Depends(get_db),
    service: UserGovernanceService = Depends(_users_service),
) -> list[AdminUserResponse]:
    return await service.list_users(db, limit=limit, offset=offset)


@router.patch("/{user_id}/role", response_model=AdminUserResponse)
async def change_user_role(
    user_id: uuid.UUID,
    payload: UpdateUserRoleRequest,
    actor: AuthenticatedActor = Depends(require_permission(PermissionCode.ROLES_ASSIGN)),
    db: AsyncSession = Depends(get_db),
    ctx: RequestContext = Depends(get_request_context),
    service: UserGovernanceService = Depends(_users_service),
) -> AdminUserResponse:
    return await service.update_role(db, actor, user_id, payload, ctx)


@router.patch("/{user_id}/status", response_model=AdminUserResponse)
async def change_user_status(
    user_id: uuid.UUID,
    payload: UpdateUserStatusRequest,
    actor: AuthenticatedActor = Depends(require_permission(PermissionCode.USERS_MANAGE)),
    db: AsyncSession = Depends(get_db),
    ctx: RequestContext = Depends(get_request_context),
    service: UserGovernanceService = Depends(_users_service),
) -> AdminUserResponse:
    return await service.update_status(db, actor, user_id, payload, ctx)


@router.post("/{user_id}/revoke-sessions", response_model=RevokeResultResponse)
async def revoke_user_sessions(
    user_id: uuid.UUID,
    actor: AuthenticatedActor = Depends(require_permission(PermissionCode.SESSIONS_REVOKE_ANY)),
    db: AsyncSession = Depends(get_db),
    ctx: RequestContext = Depends(get_request_context),
    settings: Settings = Depends(get_app_settings),
    clock: ClockProvider = Depends(get_clock),
) -> RevokeResultResponse:
    session_service = SessionManagementService(settings=settings, clock=clock)
    return await session_service.revoke_all_sessions_for_user(
        db,
        target_user_id=user_id,
        actor_user_id=actor.user.id,
        reason="ADMIN_FORCED_REVOKE",
        ctx=ctx,
    )
