from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, UnauthorizedError, ValidationDomainError
from app.db.models import UserModel, UserRecoveryCodeModel
from app.modules.audit.service import AuditEventInput, AuditService
from app.modules.auth.crypto import PasswordHasher, constant_time_equals, hash_opaque_token
from app.modules.auth.mfa import MfaService, TotpSetupBundle
from app.modules.rbac.dependencies import AuthenticatedActor, RequestContext
from app.ports.clock import ClockProvider


class MfaFlowService:
    """MFA enrollment, verification, recovery-code rotation, and deactivation."""

    def __init__(self, clock: ClockProvider, hasher: PasswordHasher, mfa: MfaService) -> None:
        self._clock = clock
        self._hasher = hasher
        self._mfa = mfa

    async def setup_mfa(
        self, db: AsyncSession, actor: AuthenticatedActor, ctx: RequestContext
    ) -> TotpSetupBundle:
        if actor.user.totp_enabled:
            raise ConflictError(
                "2FA is already enabled; disable it with verification first",
                code="MFA_ALREADY_ENABLED",
            )
        bundle = self._mfa.create_setup_bundle(actor.user.email)
        actor.user.totp_secret = bundle.secret
        await AuditService.record(
            db,
            AuditEventInput(
                actor_user_id=actor.user.id,
                event_type="MFA_SETUP_INITIATED",
                outcome="SUCCESS",
                ip_address=ctx.ip_address,
                user_agent=ctx.user_agent,
                request_id=ctx.request_id,
            ),
        )
        await db.commit()
        return bundle

    async def confirm_mfa(
        self, db: AsyncSession, actor: AuthenticatedActor, code: str, ctx: RequestContext
    ) -> list[str]:
        if actor.user.totp_enabled:
            raise ConflictError("2FA is already enabled", code="MFA_ALREADY_ENABLED")
        if not actor.user.totp_secret:
            raise ValidationDomainError(
                "MFA setup has not been initiated", code="MFA_NOT_INITIATED"
            )
        if not self._mfa.verify_totp(actor.user.totp_secret, code):
            raise UnauthorizedError("Invalid TOTP verification code", code="INVALID_MFA_CODE")

        actor.user.totp_enabled = True
        recovery_codes = self._mfa.generate_recovery_codes(8)
        await self._replace_recovery_codes(db, actor.user, recovery_codes)
        await AuditService.record(
            db,
            AuditEventInput(
                actor_user_id=actor.user.id,
                event_type="MFA_ENABLED",
                outcome="SUCCESS",
                ip_address=ctx.ip_address,
                user_agent=ctx.user_agent,
                request_id=ctx.request_id,
            ),
        )
        await db.commit()
        return recovery_codes

    async def disable_mfa(
        self,
        db: AsyncSession,
        actor: AuthenticatedActor,
        password: str,
        code: str,
        ctx: RequestContext,
    ) -> None:
        if not actor.user.totp_enabled:
            raise ValidationDomainError("MFA is already disabled", code="MFA_ALREADY_DISABLED")
        if not await self._hasher.verify_async(password, actor.user.password_hash):
            raise UnauthorizedError("Invalid password", code="INVALID_CREDENTIALS")
        if not await self.verify_totp_or_recovery(db, actor.user, code, self._clock.now()):
            raise UnauthorizedError("Invalid 2FA or recovery code", code="INVALID_MFA_CODE")

        actor.user.totp_enabled = False
        actor.user.totp_secret = None
        await AuditService.record(
            db,
            AuditEventInput(
                actor_user_id=actor.user.id,
                event_type="MFA_DISABLED",
                outcome="SUCCESS",
                ip_address=ctx.ip_address,
                user_agent=ctx.user_agent,
                request_id=ctx.request_id,
            ),
        )
        await db.commit()

    async def verify_totp_or_recovery(
        self, db: AsyncSession, user: UserModel, code: str, now: datetime
    ) -> bool:
        cleaned = code.strip()
        if user.totp_secret and self._mfa.verify_totp(user.totp_secret, cleaned):
            return True

        candidate_hash = hash_opaque_token(cleaned.upper())
        stmt = (
            select(UserRecoveryCodeModel)
            .where(
                UserRecoveryCodeModel.user_id == user.id,
                UserRecoveryCodeModel.used_at.is_(None),
            )
            .with_for_update()
        )
        recovery_rows = (await db.execute(stmt)).scalars().all()
        for row in recovery_rows:
            if constant_time_equals(row.code_hash, candidate_hash):
                row.used_at = now
                await db.flush()
                return True
        return False

    async def _replace_recovery_codes(
        self, db: AsyncSession, user: UserModel, recovery_codes: list[str]
    ) -> None:
        old_codes = (
            (
                await db.execute(
                    select(UserRecoveryCodeModel).where(UserRecoveryCodeModel.user_id == user.id)
                )
            )
            .scalars()
            .all()
        )
        for old in old_codes:
            await db.delete(old)
        for plain_code in recovery_codes:
            db.add(
                UserRecoveryCodeModel(
                    user_id=user.id,
                    code_hash=hash_opaque_token(plain_code.upper()),
                )
            )
