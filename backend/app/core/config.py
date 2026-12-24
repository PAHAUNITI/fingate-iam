from __future__ import annotations

from decimal import Decimal
from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Fail-fast application configuration loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    APP_ENV: Literal["development", "test", "production"] = "development"
    APP_HOST: str = "127.0.0.1"
    APP_PORT: int = Field(default=8000, ge=1, le=65535)
    APP_BASE_URL: str = "http://127.0.0.1:8000"

    DATABASE_URL: str
    TEST_DATABASE_URL: str | None = None
    MIGRATION_DATABASE_URL: str | None = None

    JWT_SECRET_KEY: str = Field(min_length=32)
    JWT_ALGORITHM: Literal["HS256"] = "HS256"
    ACCESS_TOKEN_TTL_SECONDS: int = Field(default=900, ge=60, le=900)
    REFRESH_TOKEN_TTL_SECONDS: int = Field(default=604800, ge=3600, le=2592000)
    MFA_CHALLENGE_TTL_SECONDS: int = Field(default=300, ge=60, le=900)

    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: Literal["strict", "lax"] = "strict"

    LOCKOUT_MAX_ATTEMPTS: int = Field(default=5, ge=3, le=10)
    LOCKOUT_DURATION_SECONDS: int = Field(default=300, ge=30, le=86400)
    STEP_UP_AMOUNT_THRESHOLD: Decimal = Field(default=Decimal("50000.00"), gt=Decimal("0"))
    STEP_UP_WINDOW_SECONDS: int = Field(default=300, ge=60, le=900)

    CORS_ALLOWED_ORIGINS: str = "http://127.0.0.1:5173,http://localhost:5173"

    @field_validator("DATABASE_URL")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        if not value.startswith("postgresql"):
            raise ValueError("DATABASE_URL must target PostgreSQL")
        return value

    @field_validator("JWT_SECRET_KEY")
    @classmethod
    def validate_jwt_secret(cls, value: str) -> str:
        if "CHANGE_ME" in value or len(set(value)) < 8:
            raise ValueError("JWT_SECRET_KEY must be a non-default secret with sufficient entropy")
        return value

    @field_validator("CORS_ALLOWED_ORIGINS")
    @classmethod
    def validate_cors_origins(cls, value: str) -> str:
        origins = [item.strip() for item in value.split(",") if item.strip()]
        if any(item == "*" for item in origins):
            raise ValueError("Wildcard '*' is forbidden in CORS_ALLOWED_ORIGINS")
        return value

    @model_validator(mode="after")
    def validate_security_invariants(self) -> Settings:
        if self.REFRESH_TOKEN_TTL_SECONDS <= self.ACCESS_TOKEN_TTL_SECONDS:
            raise ValueError("REFRESH_TOKEN_TTL_SECONDS must exceed ACCESS_TOKEN_TTL_SECONDS")
        if self.APP_ENV == "production" and not self.COOKIE_SECURE:
            raise ValueError("COOKIE_SECURE must be True in production")
        return self

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ALLOWED_ORIGINS.split(",") if origin.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached validated Settings instance."""
    return Settings()  # type: ignore[call-arg]
