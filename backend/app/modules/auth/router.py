from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.auth.cookies import (
    ACCESS_COOKIE,
    MFA_COOKIE,
    REFRESH_COOKIE,
    clear_auth_cookies,
    clear_mfa_cookie,
    set_mfa_challenge_cookies,
    set_session_cookies,
)
from app.modules.auth.password_policy import PasswordPolicy
from app.modules.auth.schemas import (
    AuthOutcomeResponse,
    AuthPolicySummaryResponse,
    DemoLoginRequest,
    DemoRoleDescriptor,
    DemoStatusResponse,
    LoginRequest,
    MfaDisableRequest,
    MfaEnableConfirmResponse,
    MfaSetupConfirmRequest,
    MfaSetupResponse,
    MfaVerifyRequest,
    RegisterRequest,
    RoleMatrixEntry,
    UserProfileResponse,
)
from app.modules.auth.service import DEMO_ACCOUNTS, AuthService, to_user_profile
from app.modules.rbac.constants import ROLE_DESCRIPTIONS, PermissionCode, RoleCode
from app.modules.rbac.dependencies import (
    AuthenticatedActor,
    RequestContext,
    get_app_settings,
    get_clock,
    get_current_actor,
    get_db,
    get_request_context,
    require_permission,
)
from app.modules.rbac.policy import RbacPolicy
from app.ports.clock import ClockProvider

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _auth_service(
    settings: Settings = Depends(get_app_settings),
    clock: ClockProvider = Depends(get_clock),
) -> AuthService:
    return AuthService(settings=settings, clock=clock)


@router.post("/register", response_model=UserProfileResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    db: AsyncSession = Depends(get_db),
    ctx: RequestContext = Depends(get_request_context),
    service: AuthService = Depends(_auth_service),
) -> UserProfileResponse:
    return await service.register(db, payload, ctx)


@router.post("/login", response_model=AuthOutcomeResponse)
async def login(
    payload: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
    ctx: RequestContext = Depends(get_request_context),
    settings: Settings = Depends(get_app_settings),
    service: AuthService = Depends(_auth_service),
) -> AuthOutcomeResponse:
    outcome = await service.login(db, payload, ctx)
    if outcome.mfa_required and outcome.mfa_token and outcome.csrf_token:
        set_mfa_challenge_cookies(
            response, settings, mfa_token=outcome.mfa_token, csrf_token=outcome.csrf_token
        )
        return AuthOutcomeResponse(status="MFA_REQUIRED", mfa_required=True)

    if outcome.session_bundle is None:
        raise RuntimeError("Session bundle missing for authenticated login")
    bundle = outcome.session_bundle
    set_session_cookies(
        response,
        settings,
        access_token=bundle.access_token,
        refresh_token=bundle.refresh_token,
        csrf_token=bundle.csrf_token,
    )
    return AuthOutcomeResponse(status="AUTHENTICATED", mfa_required=False, user=bundle.user)


@router.get("/demo-status", response_model=DemoStatusResponse)
async def demo_status(
    settings: Settings = Depends(get_app_settings),
) -> DemoStatusResponse:
    if settings.APP_ENV not in ("development", "test"):
        return DemoStatusResponse(enabled=False, roles=[])
    return DemoStatusResponse(
        enabled=True,
        roles=[
            DemoRoleDescriptor(role=role_code, label=meta[1], hint=meta[2])
            for role_code, meta in DEMO_ACCOUNTS.items()
        ],
    )


@router.post("/demo-login", response_model=AuthOutcomeResponse)
async def demo_login(
    payload: DemoLoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
    ctx: RequestContext = Depends(get_request_context),
    settings: Settings = Depends(get_app_settings),
    service: AuthService = Depends(_auth_service),
) -> AuthOutcomeResponse:
    bundle = await service.demo_login(db, payload.role, ctx)
    set_session_cookies(
        response,
        settings,
        access_token=bundle.access_token,
        refresh_token=bundle.refresh_token,
        csrf_token=bundle.csrf_token,
    )
    return AuthOutcomeResponse(status="AUTHENTICATED", mfa_required=False, user=bundle.user)


@router.post("/mfa/verify", response_model=AuthOutcomeResponse)
async def verify_mfa(
    payload: MfaVerifyRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
    ctx: RequestContext = Depends(get_request_context),
    settings: Settings = Depends(get_app_settings),
    service: AuthService = Depends(_auth_service),
) -> AuthOutcomeResponse:
    bundle = await service.verify_mfa_challenge(
        db, request.cookies.get(MFA_COOKIE), payload.code, ctx
    )
    clear_mfa_cookie(response, settings)
    set_session_cookies(
        response,
        settings,
        access_token=bundle.access_token,
        refresh_token=bundle.refresh_token,
        csrf_token=bundle.csrf_token,
    )
    return AuthOutcomeResponse(status="AUTHENTICATED", mfa_required=False, user=bundle.user)


@router.post("/refresh", response_model=AuthOutcomeResponse)
async def refresh_tokens(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
    ctx: RequestContext = Depends(get_request_context),
    settings: Settings = Depends(get_app_settings),
    service: AuthService = Depends(_auth_service),
) -> AuthOutcomeResponse:
    bundle = await service.refresh_session(db, request.cookies.get(REFRESH_COOKIE), ctx)
    set_session_cookies(
        response,
        settings,
        access_token=bundle.access_token,
        refresh_token=bundle.refresh_token,
        csrf_token=bundle.csrf_token,
    )
    return AuthOutcomeResponse(status="REFRESHED", mfa_required=False, user=bundle.user)


@router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
    ctx: RequestContext = Depends(get_request_context),
    settings: Settings = Depends(get_app_settings),
    service: AuthService = Depends(_auth_service),
) -> dict[str, str]:
    await service.logout(
        db,
        raw_refresh=request.cookies.get(REFRESH_COOKIE),
        raw_access=request.cookies.get(ACCESS_COOKIE),
        ctx=ctx,
    )
    clear_auth_cookies(response, settings)
    return {"status": "LOGGED_OUT"}


@router.get("/me", response_model=UserProfileResponse)
async def get_me(actor: AuthenticatedActor = Depends(get_current_actor)) -> UserProfileResponse:
    return to_user_profile(actor.user)


@router.get("/policy", response_model=AuthPolicySummaryResponse)
async def get_auth_policy(
    actor: AuthenticatedActor = Depends(get_current_actor),
    settings: Settings = Depends(get_app_settings),
) -> AuthPolicySummaryResponse:
    matrix = [
        RoleMatrixEntry(
            role=role_code,
            name=ROLE_DESCRIPTIONS[role_code][0],
            description=ROLE_DESCRIPTIONS[role_code][1],
            permissions=RbacPolicy.permissions_for(role_code),
        )
        for role_code in RoleCode
    ]
    return AuthPolicySummaryResponse(
        access_token_ttl_seconds=settings.ACCESS_TOKEN_TTL_SECONDS,
        refresh_token_ttl_seconds=settings.REFRESH_TOKEN_TTL_SECONDS,
        mfa_challenge_ttl_seconds=settings.MFA_CHALLENGE_TTL_SECONDS,
        lockout_max_attempts=settings.LOCKOUT_MAX_ATTEMPTS,
        lockout_duration_seconds=settings.LOCKOUT_DURATION_SECONDS,
        step_up_amount_threshold=str(settings.STEP_UP_AMOUNT_THRESHOLD),
        password_min_length=PasswordPolicy.MIN_LENGTH,
        password_max_length=PasswordPolicy.MAX_LENGTH,
        cookie_samesite=settings.COOKIE_SAMESITE,
        cookie_httponly=True,
        current_role=actor.role,
        current_permissions=RbacPolicy.permissions_for(actor.role),
        rbac_matrix=matrix,
    )


@router.post("/mfa/setup", response_model=MfaSetupResponse)
async def setup_mfa(
    actor: AuthenticatedActor = Depends(require_permission(PermissionCode.MFA_MANAGE_OWN)),
    db: AsyncSession = Depends(get_db),
    ctx: RequestContext = Depends(get_request_context),
    service: AuthService = Depends(_auth_service),
) -> MfaSetupResponse:
    bundle = await service.setup_mfa(db, actor, ctx)
    return MfaSetupResponse(
        secret=bundle.secret, otpauth_uri=bundle.otpauth_uri, qr_svg=bundle.qr_svg
    )


@router.post("/mfa/confirm", response_model=MfaEnableConfirmResponse)
async def confirm_mfa(
    payload: MfaSetupConfirmRequest,
    actor: AuthenticatedActor = Depends(require_permission(PermissionCode.MFA_MANAGE_OWN)),
    db: AsyncSession = Depends(get_db),
    ctx: RequestContext = Depends(get_request_context),
    service: AuthService = Depends(_auth_service),
) -> MfaEnableConfirmResponse:
    codes = await service.confirm_mfa(db, actor, payload.code, ctx)
    return MfaEnableConfirmResponse(totp_enabled=True, recovery_codes=codes)


@router.post("/mfa/disable")
async def disable_mfa(
    payload: MfaDisableRequest,
    actor: AuthenticatedActor = Depends(require_permission(PermissionCode.MFA_MANAGE_OWN)),
    db: AsyncSession = Depends(get_db),
    ctx: RequestContext = Depends(get_request_context),
    service: AuthService = Depends(_auth_service),
) -> dict[str, bool]:
    await service.disable_mfa(db, actor, payload.password, payload.code, ctx)
    return {"totp_enabled": False}
