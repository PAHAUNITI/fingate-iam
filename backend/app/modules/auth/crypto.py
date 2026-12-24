from __future__ import annotations

import asyncio
import hashlib
import hmac
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher as Argon2Hasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.modules.rbac.constants import RoleCode

DUMMY_ARGON2_HASH: str = Argon2Hasher(time_cost=3, memory_cost=65536, parallelism=4).hash(
    "FinGate-ConstantTime-TimingSafe-Sentinel"
)


@dataclass(frozen=True, slots=True)
class AccessTokenClaims:
    sub: uuid.UUID
    jti: uuid.UUID
    role: RoleCode
    exp: datetime
    iat: datetime


class PasswordHasher:
    """Argon2id password hashing and verification service (OWASP parameters)."""

    def __init__(self) -> None:
        self._hasher = Argon2Hasher(time_cost=3, memory_cost=65536, parallelism=4)

    def hash(self, plain_password: str) -> str:
        return self._hasher.hash(plain_password)

    def verify(self, plain_password: str, encoded_hash: str) -> bool:
        if not encoded_hash:
            return False
        try:
            return self._hasher.verify(encoded_hash, plain_password)
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            return False

    async def hash_async(self, plain_password: str) -> str:
        return await asyncio.to_thread(self.hash, plain_password)

    async def verify_async(self, plain_password: str, encoded_hash: str) -> bool:
        return await asyncio.to_thread(self.verify, plain_password, encoded_hash)


class TokenService:
    """JWT access/challenge token (HS256 only) and opaque token manager."""

    def __init__(self, secret_key: str, algorithm: str = "HS256") -> None:
        self._secret_key = secret_key
        self._algorithm = algorithm

    def issue_access_token(
        self,
        *,
        user_id: uuid.UUID,
        role: RoleCode,
        now: datetime,
        ttl_seconds: int,
        jti: uuid.UUID | None = None,
    ) -> tuple[str, uuid.UUID, datetime]:
        token_jti = jti or uuid.uuid4()
        iat_dt = now.astimezone(UTC).replace(microsecond=0)
        exp_dt = iat_dt + timedelta(seconds=ttl_seconds)
        payload = {
            "sub": str(user_id),
            "jti": str(token_jti),
            "role": role.value,
            "iat": int(iat_dt.timestamp()),
            "exp": int(exp_dt.timestamp()),
            "typ": "access",
        }
        encoded = jwt.encode(payload, self._secret_key, algorithm=self._algorithm)
        return encoded, token_jti, exp_dt

    def decode_access_token(self, token: str, *, now: datetime) -> AccessTokenClaims:
        payload = self._decode_raw(
            token, now=now, expected_typ="access", required=("sub", "jti", "role")
        )
        try:
            return AccessTokenClaims(
                sub=uuid.UUID(str(payload["sub"])),
                jti=uuid.UUID(str(payload["jti"])),
                role=RoleCode(str(payload["role"])),
                exp=datetime.fromtimestamp(int(payload["exp"]), tz=UTC),
                iat=datetime.fromtimestamp(int(payload["iat"]), tz=UTC),
            )
        except (ValueError, KeyError, TypeError) as exc:
            raise ValueError("INVALID_TOKEN_CLAIMS") from exc

    def issue_mfa_challenge_token(
        self, *, user_id: uuid.UUID, now: datetime, ttl_seconds: int
    ) -> str:
        iat_dt = now.astimezone(UTC).replace(microsecond=0)
        exp_dt = iat_dt + timedelta(seconds=ttl_seconds)
        payload = {
            "sub": str(user_id),
            "iat": int(iat_dt.timestamp()),
            "exp": int(exp_dt.timestamp()),
            "typ": "mfa_challenge",
        }
        return jwt.encode(payload, self._secret_key, algorithm=self._algorithm)

    def decode_mfa_challenge_token(self, token: str, *, now: datetime) -> uuid.UUID:
        payload = self._decode_raw(token, now=now, expected_typ="mfa_challenge", required=("sub",))
        try:
            return uuid.UUID(str(payload["sub"]))
        except ValueError as exc:
            raise ValueError("INVALID_TOKEN_CLAIMS") from exc

    def _decode_raw(
        self,
        token: str,
        *,
        now: datetime,
        expected_typ: str,
        required: tuple[str, ...],
    ) -> dict[str, Any]:
        try:
            payload: dict[str, Any] = jwt.decode(
                token,
                self._secret_key,
                algorithms=[self._algorithm],
                options={
                    "verify_exp": False,
                    "verify_iat": False,
                    "require": [*required, "exp", "iat", "typ"],
                },
            )
            iat_ts = int(payload["iat"])
            exp_ts = int(payload["exp"])
        except (jwt.PyJWTError, ValueError, TypeError) as exc:
            raise ValueError("INVALID_TOKEN") from exc

        if payload.get("typ") != expected_typ:
            raise ValueError("INVALID_TOKEN_TYPE")

        now_ts = int(now.astimezone(UTC).timestamp())
        if now_ts < iat_ts:
            raise ValueError("TOKEN_IMMATURE")
        if now_ts >= exp_ts:
            raise ValueError("TOKEN_EXPIRED")
        return payload


def generate_opaque_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def hash_opaque_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def constant_time_equals(left: str, right: str) -> bool:
    return hmac.compare_digest(left.encode("utf-8"), right.encode("utf-8"))
