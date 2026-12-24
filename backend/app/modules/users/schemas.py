from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.rbac.constants import AccountStatus, RoleCode


class StrictInputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class UpdateUserRoleRequest(StrictInputModel):
    role: RoleCode
    step_up_password: str | None = Field(default=None, min_length=1, max_length=128)
    step_up_totp_code: str | None = Field(default=None, min_length=6, max_length=6)


class UpdateUserStatusRequest(StrictInputModel):
    status: AccountStatus
    step_up_password: str | None = Field(default=None, min_length=1, max_length=128)
    step_up_totp_code: str | None = Field(default=None, min_length=6, max_length=6)


class AdminUserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    role: RoleCode
    status: AccountStatus
    failed_login_attempts: int
    locked_until: datetime | None
    totp_enabled: bool
    created_at: datetime
