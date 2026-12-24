from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ForbiddenError, UnauthorizedError
from app.db.models import UserModel
from app.modules.audit.service import AuditEventInput, AuditService
from app.modules.auth.crypto import PasswordHasher
from app.modules.auth.mfa import MfaService
from app.modules.rbac.dependencies import RequestContext


async def verify_step_up_credentials(
    *,
    db: AsyncSession,
    user: UserModel,
    password: str | None,
    totp_code: str | None,
    hasher: PasswordHasher,
    mfa_service: MfaService,
    ctx: RequestContext,
) -> None:
    """Validate fresh Step-Up verification asynchronously and audit failures."""
    if not password and not totp_code:
        raise ForbiddenError(
            "Step-Up authentication required for this sensitive action",
            code="STEP_UP_REQUIRED",
        )

    if password:
        if await hasher.verify_async(password, user.password_hash):
            return
        await _record_step_up_failure(db, user, "INVALID_STEP_UP_PASSWORD", ctx)
        raise UnauthorizedError("Invalid Step-Up password", code="INVALID_STEP_UP")

    if totp_code:
        if not user.totp_enabled or not user.totp_secret:
            raise ForbiddenError("2FA is not enabled on this account", code="MFA_NOT_ENABLED")
        if mfa_service.verify_totp(user.totp_secret, totp_code):
            return
        await _record_step_up_failure(db, user, "INVALID_STEP_UP_TOTP", ctx)
        raise UnauthorizedError("Invalid Step-Up TOTP code", code="INVALID_STEP_UP")


async def _record_step_up_failure(
    db: AsyncSession, user: UserModel, reason: str, ctx: RequestContext
) -> None:
    await AuditService.record(
        db,
        AuditEventInput(
            actor_user_id=user.id,
            event_type="STEP_UP_FAILED",
            outcome="FAILURE",
            ip_address=ctx.ip_address,
            user_agent=ctx.user_agent,
            request_id=ctx.request_id,
            details={"reason": reason},
        ),
    )
    await db.commit()
