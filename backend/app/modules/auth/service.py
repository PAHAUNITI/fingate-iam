from __future__ import annotations

import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import (
    AccountLockedError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
    ValidationDomainError,
)
from app.db.models import AuthSessionModel, RoleModel, UserModel
from app.db.seed import seed_rbac_and_demo_users
from app.modules.audit.service import AuditEventInput, AuditService
from app.modules.auth.crypto import (
    DUMMY_ARGON2_HASH,
    PasswordHasher,
    TokenService,
    generate_opaque_token,
    hash_opaque_token,
)
from app.modules.auth.mfa import MfaService, TotpSetupBundle
from app.modules.auth.mfa_flow import MfaFlowService
from app.modules.auth.password_policy import PasswordPolicy
from app.modules.auth.revocation import blacklist_access_jti
from app.modules.auth.schemas import LoginRequest, RegisterRequest, UserProfileResponse
from app.modules.rbac.constants import AccountStatus, RoleCode
from app.modules.rbac.dependencies import AuthenticatedActor, RequestContext
from app.modules.rbac.policy import RbacPolicy
from app.ports.clock import ClockProvider


@dataclass(frozen=True, slots=True)
class IssuedSessionBundle:
    access_token: str
    refresh_token: str
    csrf_token: str
    user: UserProfileResponse


@dataclass(frozen=True, slots=True)
class LoginOutcome:
    mfa_required: bool
    session_bundle: IssuedSessionBundle | None = None
    mfa_token: str | None = None
    csrf_token: str | None = None


DEMO_ACCOUNTS: dict[RoleCode, tuple[str, str, str]] = {
    RoleCode.CLIENT: ("client@fingate.ru", "Клиент (Client)", "Создаёт переводы и смотрит свои"),
    RoleCode.OPERATOR: ("operator@fingate.ru", "Оператор (Operator)", "Одобряет обычные заявки"),
    RoleCode.COMPLIANCE: (
        "compliance@fingate.ru",
        "Безопасник (Compliance)",
        "Проверяет AML и Аудит ИБ",
    ),
    RoleCode.ADMIN: ("admin@fingate.ru", "Админ (Admin)", "Управляет ролями и доступом"),
}


def to_user_profile(user: UserModel) -> UserProfileResponse:
    role_code = RoleCode(user.role.code)
    return UserProfileResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=role_code,
        permissions=RbacPolicy.permissions_for(role_code),
        status=AccountStatus(user.status),
        totp_enabled=user.totp_enabled,
        created_at=user.created_at,
    )


class AuthService:
    """Core auth lifecycle: registration, login, lockout, rotation, reuse detection."""

    def __init__(self, settings: Settings, clock: ClockProvider) -> None:
        self._settings = settings
        self._clock = clock
        self._hasher = PasswordHasher()
        self._tokens = TokenService(settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
        self._mfa_flow = MfaFlowService(clock=clock, hasher=self._hasher, mfa=MfaService())

    async def register(
        self, db: AsyncSession, payload: RegisterRequest, ctx: RequestContext
    ) -> UserProfileResponse:
        self._validate_registration_payload(payload)
        normalized_email = payload.email.lower()
        client_role = await db.scalar(
            select(RoleModel).where(RoleModel.code == RoleCode.CLIENT.value)
        )
        if client_role is None:
            raise RuntimeError("Client role not seeded")

        now = self._clock.now()
        user = UserModel(
            email=normalized_email,
            full_name=payload.full_name,
            password_hash=await self._hasher.hash_async(payload.password),
            role_id=client_role.id,
            status=AccountStatus.ACTIVE.value,
            pdn_consent_at=now,
            marketing_consent_at=now if payload.marketing_consent else None,
        )
        db.add(user)
        try:
            await db.flush()
        except IntegrityError as exc:
            await db.rollback()
            raise ConflictError("Email is already registered", code="EMAIL_EXISTS") from exc

        await db.refresh(user, attribute_names=["role"])
        await AuditService.record(
            db,
            AuditEventInput(
                actor_user_id=user.id,
                event_type="USER_REGISTERED",
                outcome="SUCCESS",
                ip_address=ctx.ip_address,
                user_agent=ctx.user_agent,
                request_id=ctx.request_id,
                details={"marketing_consent": payload.marketing_consent},
            ),
        )
        await db.commit()
        return to_user_profile(user)

    async def login(
        self, db: AsyncSession, payload: LoginRequest, ctx: RequestContext
    ) -> LoginOutcome:
        now = self._clock.now()
        email = payload.email.lower()
        user = await db.scalar(select(UserModel).where(UserModel.email == email).with_for_update())
        if user is None:
            await self._hasher.verify_async(payload.password, DUMMY_ARGON2_HASH)
            await self._record_auth_failure(db, None, "USER_NOT_FOUND", ctx)
            raise UnauthorizedError("Invalid email or password", code="INVALID_CREDENTIALS")

        if user.status == AccountStatus.DISABLED.value:
            await self._record_auth_failure(db, user.id, "ACCOUNT_DISABLED", ctx)
            raise ForbiddenError("Account has been disabled", code="ACCOUNT_DISABLED")

        self._check_lockout_window(user, now)
        if not await self._hasher.verify_async(payload.password, user.password_hash):
            await self._handle_failed_password(db, user, now, ctx)

        user.failed_login_attempts = 0
        user.locked_until = None
        if user.status == AccountStatus.LOCKED.value:
            user.status = AccountStatus.ACTIVE.value

        if user.totp_enabled:
            return await self._issue_mfa_challenge(db, user, now, ctx)

        bundle = await self._open_session_for_user(db, user, now, ctx, event_type="LOGIN_SUCCESS")
        await db.commit()
        return LoginOutcome(mfa_required=False, session_bundle=bundle)

    async def demo_login(
        self, db: AsyncSession, role: RoleCode, ctx: RequestContext
    ) -> IssuedSessionBundle:
        """Issue session cookies for a seeded demo role strictly outside production."""
        if self._settings.APP_ENV not in ("development", "test"):
            raise NotFoundError("Not found", code="NOT_FOUND")
        now = self._clock.now()
        email, full_name, _hint = DEMO_ACCOUNTS[role]
        user = await db.scalar(select(UserModel).where(UserModel.email == email).with_for_update())
        if user is None:
            role_row = await db.scalar(select(RoleModel).where(RoleModel.code == role.value))
            if role_row is None:
                await seed_rbac_and_demo_users(db)
                role_row = await db.scalar(select(RoleModel).where(RoleModel.code == role.value))
            if role_row is None:
                raise RuntimeError("Demo role metadata missing")
            user = UserModel(
                email=email,
                full_name=full_name,
                password_hash=await self._hasher.hash_async(secrets.token_urlsafe(32)),
                role_id=role_row.id,
                status=AccountStatus.ACTIVE.value,
                pdn_consent_at=now,
            )
            db.add(user)
            await db.flush()
            await db.refresh(user)
        elif user.status != AccountStatus.ACTIVE.value:
            user.status = AccountStatus.ACTIVE.value
            user.failed_login_attempts = 0
            user.locked_until = None

        bundle = await self._open_session_for_user(
            db, user, now, ctx, event_type="DEMO_ROLE_LOGIN"
        )
        await db.commit()
        return bundle

    async def verify_mfa_challenge(
        self, db: AsyncSession, mfa_cookie: str | None, code: str, ctx: RequestContext
    ) -> IssuedSessionBundle:
        if not mfa_cookie:
            raise UnauthorizedError("Missing MFA challenge token", code="MFA_CHALLENGE_MISSING")
        now = self._clock.now()
        try:
            user_id = self._tokens.decode_mfa_challenge_token(mfa_cookie, now=now)
        except ValueError as exc:
            raise UnauthorizedError("Invalid or expired MFA challenge", code=str(exc)) from exc

        user = await db.scalar(select(UserModel).where(UserModel.id == user_id).with_for_update())
        if user is None or user.status == AccountStatus.DISABLED.value:
            raise UnauthorizedError("Account unavailable", code="ACCOUNT_UNAVAILABLE")
        self._check_lockout_window(user, now)

        if not await self._mfa_flow.verify_totp_or_recovery(db, user, code, now):
            await self._handle_failed_password(db, user, now, ctx, code_err="INVALID_MFA_CODE")

        user.failed_login_attempts = 0
        bundle = await self._open_session_for_user(
            db, user, now, ctx, event_type="MFA_LOGIN_SUCCESS"
        )
        await db.commit()
        return bundle

    async def refresh_session(
        self, db: AsyncSession, raw_refresh: str | None, ctx: RequestContext
    ) -> IssuedSessionBundle:
        if not raw_refresh:
            raise UnauthorizedError("Refresh token required", code="REFRESH_MISSING")

        now = self._clock.now()
        token_hash = hash_opaque_token(raw_refresh)
        stmt = (
            select(AuthSessionModel)
            .where(AuthSessionModel.refresh_token_hash == token_hash)
            .with_for_update()
        )
        session_row = await db.scalar(stmt)
        if session_row is None:
            raise UnauthorizedError("Unknown refresh token", code="INVALID_REFRESH_TOKEN")

        if session_row.used_at is not None:
            await self._burn_token_family(db, session_row, now, ctx)
            raise UnauthorizedError(
                "Refresh token reuse detected; all sessions in family revoked",
                code="TOKEN_REUSE_DETECTED",
            )

        if session_row.revoked_at is not None or session_row.expires_at <= now:
            raise UnauthorizedError("Refresh session expired or revoked", code="REFRESH_REVOKED")

        return await self._rotate_valid_session(db, session_row, now, ctx)

    async def logout(
        self,
        db: AsyncSession,
        *,
        raw_refresh: str | None,
        raw_access: str | None,
        ctx: RequestContext,
    ) -> None:
        now = self._clock.now()
        actor_id: uuid.UUID | None = None

        if raw_access:
            actor_id = await self._blacklist_raw_access(db, raw_access, now)

        if raw_refresh:
            token_hash = hash_opaque_token(raw_refresh)
            row = await db.scalar(
                select(AuthSessionModel)
                .where(AuthSessionModel.refresh_token_hash == token_hash)
                .with_for_update()
            )
            if row is not None and row.revoked_at is None:
                actor_id = actor_id or row.user_id
                row.revoked_at = now
                row.revoke_reason = "USER_LOGOUT"
                exp = now + timedelta(seconds=self._settings.ACCESS_TOKEN_TTL_SECONDS)
                await blacklist_access_jti(db, row.user_id, row.access_jti, exp)

        if actor_id is not None:
            await AuditService.record(
                db,
                AuditEventInput(
                    actor_user_id=actor_id,
                    event_type="USER_LOGOUT",
                    outcome="SUCCESS",
                    ip_address=ctx.ip_address,
                    user_agent=ctx.user_agent,
                    request_id=ctx.request_id,
                ),
            )
        await db.commit()

    async def setup_mfa(
        self, db: AsyncSession, actor: AuthenticatedActor, ctx: RequestContext
    ) -> TotpSetupBundle:
        return await self._mfa_flow.setup_mfa(db, actor, ctx)

    async def confirm_mfa(
        self, db: AsyncSession, actor: AuthenticatedActor, code: str, ctx: RequestContext
    ) -> list[str]:
        return await self._mfa_flow.confirm_mfa(db, actor, code, ctx)

    async def disable_mfa(
        self,
        db: AsyncSession,
        actor: AuthenticatedActor,
        password: str,
        code: str,
        ctx: RequestContext,
    ) -> None:
        await self._mfa_flow.disable_mfa(db, actor, password, code, ctx)

    def _validate_registration_payload(self, payload: RegisterRequest) -> None:
        if not payload.pdn_consent:
            raise ValidationDomainError(
                "Personal data processing consent (152-FZ) is required",
                code="PDN_CONSENT_REQUIRED",
            )
        pw_check = PasswordPolicy.evaluate(payload.password)
        if not pw_check.valid:
            raise ValidationDomainError(
                "Password does not satisfy security policy",
                code="PASSWORD_POLICY_VIOLATION",
                details={"violations": list(pw_check.violations)},
            )

    async def _issue_mfa_challenge(
        self, db: AsyncSession, user: UserModel, now: datetime, ctx: RequestContext
    ) -> LoginOutcome:
        mfa_token = self._tokens.issue_mfa_challenge_token(
            user_id=user.id, now=now, ttl_seconds=self._settings.MFA_CHALLENGE_TTL_SECONDS
        )
        csrf = generate_opaque_token(24)
        await AuditService.record(
            db,
            AuditEventInput(
                actor_user_id=user.id,
                event_type="MFA_CHALLENGE_ISSUED",
                outcome="SUCCESS",
                ip_address=ctx.ip_address,
                user_agent=ctx.user_agent,
                request_id=ctx.request_id,
            ),
        )
        await db.commit()
        return LoginOutcome(mfa_required=True, mfa_token=mfa_token, csrf_token=csrf)

    async def _rotate_valid_session(
        self, db: AsyncSession, session_row: AuthSessionModel, now: datetime, ctx: RequestContext
    ) -> IssuedSessionBundle:
        user = await db.scalar(select(UserModel).where(UserModel.id == session_row.user_id))
        if user is None or not RbacPolicy.is_account_active(AccountStatus(user.status)):
            raise UnauthorizedError("Account is inactive", code="ACCOUNT_INACTIVE")

        session_row.used_at = now
        await blacklist_access_jti(
            db,
            user.id,
            session_row.access_jti,
            now + timedelta(seconds=self._settings.ACCESS_TOKEN_TTL_SECONDS),
        )
        bundle = await self._issue_child_session(
            db, user=user, family_id=session_row.family_id, now=now, ctx=ctx
        )
        await AuditService.record(
            db,
            AuditEventInput(
                actor_user_id=user.id,
                event_type="TOKEN_ROTATED",
                outcome="SUCCESS",
                ip_address=ctx.ip_address,
                user_agent=ctx.user_agent,
                request_id=ctx.request_id,
                details={"family_id": str(session_row.family_id)},
            ),
        )
        await db.commit()
        return bundle

    async def _blacklist_raw_access(
        self, db: AsyncSession, raw_access: str, now: datetime
    ) -> uuid.UUID | None:
        try:
            claims = self._tokens.decode_access_token(raw_access, now=now)
            await blacklist_access_jti(db, claims.sub, claims.jti, claims.exp)
            return claims.sub
        except ValueError:
            return None

    def _check_lockout_window(self, user: UserModel, now: datetime) -> None:
        if (
            user.status == AccountStatus.LOCKED.value
            and user.locked_until is not None
            and now < user.locked_until
        ):
            remaining = int((user.locked_until - now).total_seconds())
            raise AccountLockedError(
                "Account is temporarily locked due to failed login attempts",
                retry_after=max(1, remaining),
            )

    async def _handle_failed_password(
        self,
        db: AsyncSession,
        user: UserModel,
        now: datetime,
        ctx: RequestContext,
        *,
        code_err: str = "INVALID_CREDENTIALS",
    ) -> None:
        if (
            user.status == AccountStatus.LOCKED.value
            and user.locked_until
            and now >= user.locked_until
        ):
            user.failed_login_attempts = 0
            user.status = AccountStatus.ACTIVE.value
            user.locked_until = None

        user.failed_login_attempts += 1
        if user.failed_login_attempts >= self._settings.LOCKOUT_MAX_ATTEMPTS:
            user.status = AccountStatus.LOCKED.value
            user.locked_until = now + timedelta(seconds=self._settings.LOCKOUT_DURATION_SECONDS)
            await AuditService.record(
                db,
                AuditEventInput(
                    actor_user_id=user.id,
                    event_type="ACCOUNT_LOCKED_BRUTEFORCE",
                    outcome="BLOCKED",
                    ip_address=ctx.ip_address,
                    user_agent=ctx.user_agent,
                    request_id=ctx.request_id,
                    details={"attempts": user.failed_login_attempts},
                ),
            )
            await db.commit()
            raise AccountLockedError(
                "Account locked due to too many failed attempts",
                retry_after=self._settings.LOCKOUT_DURATION_SECONDS,
            )

        await AuditService.record(
            db,
            AuditEventInput(
                actor_user_id=user.id,
                event_type="LOGIN_FAILED",
                outcome="FAILURE",
                ip_address=ctx.ip_address,
                user_agent=ctx.user_agent,
                request_id=ctx.request_id,
                details={"attempts": user.failed_login_attempts, "reason": code_err},
            ),
        )
        await db.commit()
        raise UnauthorizedError("Invalid credentials", code=code_err)

    async def _record_auth_failure(
        self, db: AsyncSession, user_id: uuid.UUID | None, reason: str, ctx: RequestContext
    ) -> None:
        await AuditService.record(
            db,
            AuditEventInput(
                actor_user_id=user_id,
                event_type="LOGIN_FAILED",
                outcome="FAILURE",
                ip_address=ctx.ip_address,
                user_agent=ctx.user_agent,
                request_id=ctx.request_id,
                details={"reason": reason},
            ),
        )
        await db.commit()

    async def _open_session_for_user(
        self,
        db: AsyncSession,
        user: UserModel,
        now: datetime,
        ctx: RequestContext,
        *,
        event_type: str,
    ) -> IssuedSessionBundle:
        family_id = uuid.uuid4()
        bundle = await self._issue_child_session(
            db, user=user, family_id=family_id, now=now, ctx=ctx
        )
        await AuditService.record(
            db,
            AuditEventInput(
                actor_user_id=user.id,
                event_type=event_type,
                outcome="SUCCESS",
                ip_address=ctx.ip_address,
                user_agent=ctx.user_agent,
                request_id=ctx.request_id,
                details={"family_id": str(family_id)},
            ),
        )
        return bundle

    async def _issue_child_session(
        self,
        db: AsyncSession,
        *,
        user: UserModel,
        family_id: uuid.UUID,
        now: datetime,
        ctx: RequestContext,
    ) -> IssuedSessionBundle:
        role_code = RoleCode(user.role.code)
        access_jwt, access_jti, _ = self._tokens.issue_access_token(
            user_id=user.id,
            role=role_code,
            now=now,
            ttl_seconds=self._settings.ACCESS_TOKEN_TTL_SECONDS,
        )
        refresh_plain = generate_opaque_token(32)
        csrf_plain = generate_opaque_token(24)

        session_row = AuthSessionModel(
            user_id=user.id,
            family_id=family_id,
            refresh_token_hash=hash_opaque_token(refresh_plain),
            access_jti=access_jti,
            device_label=ctx.user_agent[:160],
            ip_address=ctx.ip_address[:45],
            expires_at=now + timedelta(seconds=self._settings.REFRESH_TOKEN_TTL_SECONDS),
        )
        db.add(session_row)
        return IssuedSessionBundle(
            access_token=access_jwt,
            refresh_token=refresh_plain,
            csrf_token=csrf_plain,
            user=to_user_profile(user),
        )

    async def _burn_token_family(
        self,
        db: AsyncSession,
        compromised_row: AuthSessionModel,
        now: datetime,
        ctx: RequestContext,
    ) -> None:
        family_stmt = (
            select(AuthSessionModel)
            .where(AuthSessionModel.family_id == compromised_row.family_id)
            .with_for_update()
        )
        family_rows = (await db.execute(family_stmt)).scalars().all()
        access_exp = now + timedelta(seconds=self._settings.ACCESS_TOKEN_TTL_SECONDS)
        for row in family_rows:
            if row.revoked_at is None:
                row.revoked_at = now
                row.revoke_reason = "TOKEN_REUSE_DETECTED"
            await blacklist_access_jti(db, row.user_id, row.access_jti, access_exp)

        await AuditService.record(
            db,
            AuditEventInput(
                actor_user_id=compromised_row.user_id,
                event_type="TOKEN_REUSE_DETECTED",
                outcome="ALERT",
                ip_address=ctx.ip_address,
                user_agent=ctx.user_agent,
                request_id=ctx.request_id,
                details={"family_id": str(compromised_row.family_id)},
            ),
        )
        await db.commit()
