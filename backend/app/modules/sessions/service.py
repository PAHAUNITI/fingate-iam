from __future__ import annotations

import uuid
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import NotFoundError
from app.db.models import AuthSessionModel
from app.modules.audit.service import AuditEventInput, AuditService
from app.modules.auth.revocation import blacklist_access_jti
from app.modules.rbac.dependencies import AuthenticatedActor, RequestContext
from app.modules.sessions.schemas import RevokeResultResponse, SessionItemResponse
from app.ports.clock import ClockProvider


class SessionManagementService:
    """Manage user sessions with BOLA isolation, locking, and instant JTI revocation."""

    def __init__(self, settings: Settings, clock: ClockProvider) -> None:
        self._settings = settings
        self._clock = clock

    async def list_own_sessions(
        self, db: AsyncSession, actor: AuthenticatedActor
    ) -> list[SessionItemResponse]:
        now = self._clock.now()
        stmt = (
            select(AuthSessionModel)
            .where(
                AuthSessionModel.user_id == actor.user.id,
                AuthSessionModel.used_at.is_(None),
                AuthSessionModel.revoked_at.is_(None),
                AuthSessionModel.expires_at > now,
            )
            .order_by(AuthSessionModel.created_at.desc())
        )
        rows = (await db.execute(stmt)).scalars().all()
        return [
            SessionItemResponse(
                id=row.id,
                device_label=row.device_label,
                ip_address=row.ip_address,
                created_at=row.created_at,
                expires_at=row.expires_at,
                is_current=(row.access_jti == actor.jti),
            )
            for row in rows
        ]

    async def revoke_own_session(
        self,
        db: AsyncSession,
        actor: AuthenticatedActor,
        session_id: uuid.UUID,
        ctx: RequestContext,
    ) -> RevokeResultResponse:
        now = self._clock.now()
        stmt = (
            select(AuthSessionModel)
            .where(
                AuthSessionModel.id == session_id,
                AuthSessionModel.user_id == actor.user.id,
                AuthSessionModel.used_at.is_(None),
                AuthSessionModel.revoked_at.is_(None),
            )
            .with_for_update()
        )
        row = await db.scalar(stmt)
        if row is None:
            raise NotFoundError("Session not found", code="SESSION_NOT_FOUND")

        row.revoked_at = now
        row.revoke_reason = "USER_REVOKED_SESSION"
        exp = now + timedelta(seconds=self._settings.ACCESS_TOKEN_TTL_SECONDS)
        await blacklist_access_jti(db, actor.user.id, row.access_jti, exp)
        await AuditService.record(
            db,
            AuditEventInput(
                actor_user_id=actor.user.id,
                event_type="SESSION_REVOKED",
                outcome="SUCCESS",
                ip_address=ctx.ip_address,
                user_agent=ctx.user_agent,
                request_id=ctx.request_id,
                details={"revoked_session_id": str(session_id)},
            ),
        )
        await db.commit()
        return RevokeResultResponse(revoked_count=1, message="Session revoked")

    async def revoke_all_sessions_for_user(
        self,
        db: AsyncSession,
        *,
        target_user_id: uuid.UUID,
        actor_user_id: uuid.UUID,
        reason: str,
        ctx: RequestContext,
    ) -> RevokeResultResponse:
        now = self._clock.now()
        stmt = (
            select(AuthSessionModel)
            .where(
                AuthSessionModel.user_id == target_user_id,
                AuthSessionModel.revoked_at.is_(None),
            )
            .with_for_update()
        )
        rows = (await db.execute(stmt)).scalars().all()
        exp = now + timedelta(seconds=self._settings.ACCESS_TOKEN_TTL_SECONDS)
        for row in rows:
            row.revoked_at = now
            row.revoke_reason = reason
            await blacklist_access_jti(db, target_user_id, row.access_jti, exp)

        await AuditService.record(
            db,
            AuditEventInput(
                actor_user_id=actor_user_id,
                event_type="ALL_SESSIONS_REVOKED",
                outcome="SUCCESS",
                ip_address=ctx.ip_address,
                user_agent=ctx.user_agent,
                request_id=ctx.request_id,
                details={
                    "target_user_id": str(target_user_id),
                    "count": len(rows),
                    "reason": reason,
                },
            ),
        )
        await db.commit()
        return RevokeResultResponse(revoked_count=len(rows), message="All sessions revoked")
