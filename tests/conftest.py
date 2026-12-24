from __future__ import annotations

import os
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
from dotenv import dotenv_values
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.db.seed import seed_rbac_and_demo_users
from app.db.session import create_engine_and_sessionmaker
from app.main import create_app
from app.ports.clock import MutableTestClock

ROOT_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def test_settings() -> Settings:
    env_file = dotenv_values(ROOT_DIR / ".env")
    test_db_url = os.environ.get("TEST_DATABASE_URL") or env_file.get("TEST_DATABASE_URL")
    mig_db_url = os.environ.get("MIGRATION_DATABASE_URL") or env_file.get("MIGRATION_DATABASE_URL")
    jwt_secret = os.environ.get("JWT_SECRET_KEY") or env_file.get("JWT_SECRET_KEY")
    if not test_db_url or not mig_db_url or not jwt_secret:
        raise RuntimeError(
            "TEST_DATABASE_URL, MIGRATION_DATABASE_URL and JWT_SECRET_KEY must be configured"
        )
    test_admin_url = mig_db_url.rsplit("/", 1)[0] + "/fingate_iam_test"
    return Settings(
        APP_ENV="test",
        DATABASE_URL=test_db_url,
        TEST_DATABASE_URL=test_db_url,
        MIGRATION_DATABASE_URL=test_admin_url,
        JWT_SECRET_KEY=jwt_secret,
        COOKIE_SECURE=False,
        COOKIE_SAMESITE="strict",
    )


@pytest.fixture(scope="session")
async def db_session_factory(
    test_settings: Settings,
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine, factory = create_engine_and_sessionmaker(test_settings.DATABASE_URL)
    yield factory
    await engine.dispose()


@pytest.fixture(scope="session")
async def admin_session_factory(
    test_settings: Settings,
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine, factory = create_engine_and_sessionmaker(test_settings.MIGRATION_DATABASE_URL)
    yield factory
    await engine.dispose()


@pytest.fixture
def test_clock() -> MutableTestClock:
    return MutableTestClock()


@pytest.fixture
async def clean_db(
    db_session_factory: async_sessionmaker[AsyncSession],
    admin_session_factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    async with admin_session_factory() as admin_session:
        await admin_session.execute(
            text(
                "TRUNCATE TABLE audit_logs, fintech_operations, revoked_access_tokens, "
                "auth_sessions, user_recovery_codes, users, role_permissions, permissions, roles "
                "RESTART IDENTITY CASCADE"
            )
        )
        await seed_rbac_and_demo_users(admin_session)
        await admin_session.commit()
    yield db_session_factory


@pytest.fixture
async def api_client(
    test_settings: Settings,
    test_clock: MutableTestClock,
    clean_db: async_sessionmaker[AsyncSession],
) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(settings=test_settings, clock=test_clock, session_factory=clean_db)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as client:
        yield client
