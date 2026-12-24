from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import NotFoundError, ValidationDomainError
from app.db.models import RoleModel, UserModel
from app.modules.audit.service import AuditEventInput, AuditService
from app.modules.auth.crypto import PasswordHasher
from app.modules.auth.mfa import MfaService
from app.modules.auth.step_up import verify_step_up_credentials
from app.modules.rbac.constants import AccountStatus, RoleCode
from app.modules.rbac.dependencies import AuthenticatedActor, RequestContext
from app.modules.sessions.service import SessionManagementService
from app.modules.users.schemas import (
    AdminUserResponse,
    UpdateUserRoleRequest,
    UpdateUserStatusRequest,
)
from app.ports.clock import ClockProvider


def _to_admin_user(user: UserModel) -> AdminUserResponse:
    return AdminUserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=RoleCode(user.role.code),
        status=AccountStatus(user.status),
        failed_login_attempts=user.failed_login_attempts,
        locked_until=user.locked_until,
        totp_enabled=user.totp_enabled,
        created_at=user.created_at,
    )


class UserGovernanceService:
    """Admin IAM governance: listing, role assignment, lock/disable with Step-Up."""

    def __init__(self, settings: Settings, clock: ClockProvider) -> None:
        self._settings = settings
        self._clock = clock
        self._hasher = PasswordHasher()
        self._mfa = MfaService()
        self._sessions = SessionManagementService(settings=settings, clock=clock)

    async def list_users(
        self, db: AsyncSession, *, limit: int = 100, offset: int = 0
    ) -> list[AdminUserResponse]:
        stmt = select(UserModel).order_by(UserModel.created_at.desc()).limit(limit).offset(offset)
        users = (await db.execute(stmt)).scalars().all()
        return [_to_admin_user(u) for u in users]

    async def update_role(
        self,
        db: AsyncSession,
        actor: AuthenticatedActor,
        target_user_id: uuid.UUID,
        payload: UpdateUserRoleRequest,
        ctx: RequestContext,
    ) -> AdminUserResponse:
        await verify_step_up_credentials(
            db=db,
            user=actor.user,
            password=payload.step_up_password,
            totp_code=payload.step_up_totp_code,
            hasher=self._hasher,
            mfa_service=self._mfa,
            ctx=ctx,
        )
        target = await db.scalar(
            select(UserModel).where(UserModel.id == target_user_id).with_for_update()
        )
        if target is None:
            raise NotFoundError("Target user not found", code="USER_NOT_FOUND")
        new_role = await db.scalar(select(RoleModel).where(RoleModel.code == payload.role.value))
        if new_role is None:
            raise ValidationDomainError("Unknown role", code="INVALID_ROLE")

        old_role = target.role.code
        target.role_id = new_role.id
        await db.flush()
        await db.refresh(target, attribute_names=["role"])
        await self._sessions.revoke_all_sessions_for_user(
            db,
            target_user_id=target.id,
            actor_user_id=actor.user.id,
            reason="ADMIN_ROLE_CHANGED",
            ctx=ctx,
        )
        await self._record_user_event(
            db,
            actor_id=actor.user.id,
            event_type="USER_ROLE_CHANGED",
            details={
                "target_user_id": str(target.id),
                "old_role": old_role,
                "new_role": payload.role.value,
            },
            ctx=ctx,
        )
        await db.commit()
        return _to_admin_user(target)

    async def update_status(
        self,
        db: AsyncSession,
        actor: AuthenticatedActor,
        target_user_id: uuid.UUID,
        payload: UpdateUserStatusRequest,
        ctx: RequestContext,
    ) -> AdminUserResponse:
        await verify_step_up_credentials(
            db=db,
            user=actor.user,
            password=payload.step_up_password,
            totp_code=payload.step_up_totp_code,
            hasher=self._hasher,
            mfa_service=self._mfa,
            ctx=ctx,
        )
        target = await db.scalar(
            select(UserModel).where(UserModel.id == target_user_id).with_for_update()
        )
        if target is None:
            raise NotFoundError("Target user not found", code="USER_NOT_FOUND")
        if target.id == actor.user.id and payload.status != AccountStatus.ACTIVE:
            raise ValidationDomainError(
                "Administrator cannot disable own account", code="SELF_LOCKOUT_FORBIDDEN"
            )

        old_status = target.status
        await self._apply_status_transition(db, actor, target, payload.status, ctx)
        await self._record_user_event(
            db,
            actor_id=actor.user.id,
            event_type="USER_STATUS_CHANGED",
            details={
                "target_user_id": str(target.id),
                "old_status": old_status,
                "new_status": payload.status.value,
            },
            ctx=ctx,
        )
        await db.commit()
        await db.refresh(target, attribute_names=["role"])
        return _to_admin_user(target)

    async def _apply_status_transition(
        self,
        db: AsyncSession,
        actor: AuthenticatedActor,
        target: UserModel,
        new_status: AccountStatus,
        ctx: RequestContext,
    ) -> None:
        target.status = new_status.value
        if new_status == AccountStatus.ACTIVE:
            target.failed_login_attempts = 0
            target.locked_until = None
            return
        await self._sessions.revoke_all_sessions_for_user(
            db,
            target_user_id=target.id,
            actor_user_id=actor.user.id,
            reason=f"ADMIN_STATUS_{new_status.value}",
            ctx=ctx,
        )

    @staticmethod
    async def _record_user_event(
        db: AsyncSession,
        *,
        actor_id: uuid.UUID,
        event_type: str,
        details: dict[str, object],
        ctx: RequestContext,
    ) -> None:
        await AuditService.record(
            db,
            AuditEventInput(
                actor_user_id=actor_id,
                event_type=event_type,
                outcome="SUCCESS",
                ip_address=ctx.ip_address,
                user_agent=ctx.user_agent,
                request_id=ctx.request_id,
                details=details,
            ),
        )
