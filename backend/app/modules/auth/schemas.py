from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.modules.rbac.constants import AccountStatus, RoleCode

StrippedName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)
]
StrippedCode = Annotated[str, StringConstraints(strip_whitespace=True, min_length=4, max_length=32)]


class StrictInputModel(BaseModel):
    """Base input DTO rejecting extra fields without altering passwords."""

    model_config = ConfigDict(extra="forbid")


class RegisterRequest(StrictInputModel):
    email: EmailStr
    full_name: StrippedName
    password: str = Field(min_length=1, max_length=128)
    pdn_consent: bool
    marketing_consent: bool = False


class LoginRequest(StrictInputModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class DemoLoginRequest(StrictInputModel):
    role: RoleCode


class DemoRoleDescriptor(BaseModel):
    role: RoleCode
    label: str
    hint: str


class DemoStatusResponse(BaseModel):
    enabled: bool
    roles: list[DemoRoleDescriptor]


class MfaVerifyRequest(StrictInputModel):
    code: StrippedCode


class MfaSetupConfirmRequest(StrictInputModel):
    code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=6, max_length=6)]


class MfaDisableRequest(StrictInputModel):
    password: str = Field(min_length=1, max_length=128)
    code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=6, max_length=32)]


class UserProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    role: RoleCode
    permissions: list[str]
    status: AccountStatus
    totp_enabled: bool
    created_at: datetime


class AuthOutcomeResponse(BaseModel):
    status: str
    mfa_required: bool = False
    user: UserProfileResponse | None = None
    step_up_expires_at: datetime | None = None


class MfaSetupResponse(BaseModel):
    secret: str
    otpauth_uri: str
    qr_svg: str


class MfaEnableConfirmResponse(BaseModel):
    totp_enabled: bool
    recovery_codes: list[str]


class RoleMatrixEntry(BaseModel):
    role: RoleCode
    name: str
    description: str
    permissions: list[str]


class AuthPolicySummaryResponse(BaseModel):
    access_token_ttl_seconds: int
    refresh_token_ttl_seconds: int
    mfa_challenge_ttl_seconds: int
    lockout_max_attempts: int
    lockout_duration_seconds: int
    step_up_amount_threshold: str
    password_min_length: int
    password_max_length: int
    cookie_samesite: str
    cookie_httponly: bool
    current_role: RoleCode
    current_permissions: list[str]
    rbac_matrix: list[RoleMatrixEntry]
