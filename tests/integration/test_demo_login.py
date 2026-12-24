from __future__ import annotations

import allure
import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.main import create_app
from app.ports.clock import MutableTestClock


@pytest.mark.integration
@allure.feature("Demo Quick-Login (Dev/Test Guarded)")
class TestDemoQuickLogin:
    @allure.id("TC-AUTH-024")
    async def test_demo_status_and_quick_login_work_in_test_env(
        self,
        api_client: httpx.AsyncClient,
    ) -> None:
        status_res = await api_client.get("/api/auth/demo-status")
        assert status_res.status_code == 200
        body = status_res.json()
        assert body["enabled"] is True
        assert {item["role"] for item in body["roles"]} == {
            "Client",
            "Operator",
            "Compliance",
            "Admin",
        }

        for role in ("Client", "Operator", "Compliance", "Admin"):
            login_res = await api_client.post("/api/auth/demo-login", json={"role": role})
            assert login_res.status_code == 200
            data = login_res.json()
            assert data["user"]["role"] == role
            assert "fg_access" in api_client.cookies
            assert "fg_csrf" in api_client.cookies

            me_res = await api_client.get("/api/auth/me")
            assert me_res.status_code == 200
            assert me_res.json()["role"] == role

        bad_res = await api_client.post(
            "/api/auth/demo-login", json={"role": "Client", "password": "hack"}
        )
        assert bad_res.status_code == 422

    @allure.id("TC-AUTH-024")
    async def test_demo_login_strictly_disabled_in_production(
        self,
        test_settings: Settings,
        test_clock: MutableTestClock,
        clean_db: async_sessionmaker[AsyncSession],
    ) -> None:
        prod_settings = Settings(
            APP_ENV="production",
            DATABASE_URL=test_settings.DATABASE_URL,
            TEST_DATABASE_URL=test_settings.TEST_DATABASE_URL,
            MIGRATION_DATABASE_URL=test_settings.MIGRATION_DATABASE_URL,
            JWT_SECRET_KEY=test_settings.JWT_SECRET_KEY,
            COOKIE_SECURE=True,
            COOKIE_SAMESITE="strict",
        )
        app = create_app(settings=prod_settings, clock=test_clock, session_factory=clean_db)
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="https://127.0.0.1:8000"
        ) as prod_client:
            status_res = await prod_client.get("/api/auth/demo-status")
            assert status_res.status_code == 200
            assert status_res.json()["enabled"] is False
            assert status_res.json()["roles"] == []

            demo_res = await prod_client.post("/api/auth/demo-login", json={"role": "Admin"})
            assert demo_res.status_code == 404
