from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.auth.cookies import clear_auth_cookies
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
from app.modules.sessions.schemas import RevokeResultResponse, SessionItemResponse
from app.modules.sessions.service import SessionManagementService
from app.ports.clock import ClockProvider

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


def _session_service(
    settings: Settings = Depends(get_app_settings),
    clock: ClockProvider = Depends(get_clock),
) -> SessionManagementService:
    return SessionManagementService(settings=settings, clock=clock)


@router.get("", response_model=list[SessionItemResponse])
async def list_sessions(
    actor: AuthenticatedActor = Depends(require_permission(PermissionCode.SESSIONS_MANAGE_OWN)),
    db: AsyncSession = Depends(get_db),
    service: SessionManagementService = Depends(_session_service),
) -> list[SessionItemResponse]:
    return await service.list_own_sessions(db, actor)


@router.delete("/{session_id}", response_model=RevokeResultResponse)
async def revoke_session(
    session_id: uuid.UUID,
    actor: AuthenticatedActor = Depends(require_permission(PermissionCode.SESSIONS_MANAGE_OWN)),
    db: AsyncSession = Depends(get_db),
    ctx: RequestContext = Depends(get_request_context),
    service: SessionManagementService = Depends(_session_service),
) -> RevokeResultResponse:
    return await service.revoke_own_session(db, actor, session_id, ctx)


@router.post("/revoke-all", response_model=RevokeResultResponse)
async def revoke_all_sessions(
    response: Response,
    actor: AuthenticatedActor = Depends(require_permission(PermissionCode.SESSIONS_MANAGE_OWN)),
    db: AsyncSession = Depends(get_db),
    ctx: RequestContext = Depends(get_request_context),
    settings: Settings = Depends(get_app_settings),
    service: SessionManagementService = Depends(_session_service),
) -> RevokeResultResponse:
    result = await service.revoke_all_sessions_for_user(
        db,
        target_user_id=actor.user.id,
        actor_user_id=actor.user.id,
        reason="USER_REVOKE_ALL",
        ctx=ctx,
    )
    clear_auth_cookies(response, settings)
    return result
