from __future__ import annotations

from fastapi import Response

from app.core.config import Settings

ACCESS_COOKIE = "fg_access"
REFRESH_COOKIE = "fg_refresh"
MFA_COOKIE = "fg_mfa"
CSRF_COOKIE = "fg_csrf"


def set_session_cookies(
    response: Response,
    settings: Settings,
    *,
    access_token: str,
    refresh_token: str,
    csrf_token: str,
) -> None:
    response.set_cookie(
        key=ACCESS_COOKIE,
        value=access_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.ACCESS_TOKEN_TTL_SECONDS,
        path="/",
    )
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=refresh_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.REFRESH_TOKEN_TTL_SECONDS,
        path="/api/auth",
    )
    response.set_cookie(
        key=CSRF_COOKIE,
        value=csrf_token,
        httponly=False,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.REFRESH_TOKEN_TTL_SECONDS,
        path="/",
    )


def set_mfa_challenge_cookies(
    response: Response,
    settings: Settings,
    *,
    mfa_token: str,
    csrf_token: str,
) -> None:
    response.set_cookie(
        key=MFA_COOKIE,
        value=mfa_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.MFA_CHALLENGE_TTL_SECONDS,
        path="/api/auth/mfa",
    )
    response.set_cookie(
        key=CSRF_COOKIE,
        value=csrf_token,
        httponly=False,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.MFA_CHALLENGE_TTL_SECONDS,
        path="/",
    )


def clear_mfa_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        MFA_COOKIE,
        path="/api/auth/mfa",
        secure=settings.COOKIE_SECURE,
        httponly=True,
        samesite=settings.COOKIE_SAMESITE,
    )


def clear_auth_cookies(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        ACCESS_COOKIE,
        path="/",
        secure=settings.COOKIE_SECURE,
        httponly=True,
        samesite=settings.COOKIE_SAMESITE,
    )
    response.delete_cookie(
        REFRESH_COOKIE,
        path="/api/auth",
        secure=settings.COOKIE_SECURE,
        httponly=True,
        samesite=settings.COOKIE_SAMESITE,
    )
    clear_mfa_cookie(response, settings)
    response.delete_cookie(
        CSRF_COOKIE,
        path="/",
        secure=settings.COOKIE_SECURE,
        httponly=False,
        samesite=settings.COOKIE_SAMESITE,
    )
