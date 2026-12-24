from __future__ import annotations

import asyncio

import allure
import httpx
import pytest
from pyotp.totp import TOTP
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.db.models import AuditLogModel
from app.main import create_app
from app.ports.clock import MutableTestClock

STRONG_PW = "V@ultFinGate#2026!"


def csrf_headers(client: httpx.AsyncClient) -> dict[str, str]:
    token = client.cookies.get("fg_csrf") or ""
    return {"X-CSRF-Token": token}


async def register_and_login(
    client: httpx.AsyncClient, email: str, password: str = STRONG_PW, full_name: str = "Тест Клиент"
) -> dict[str, object]:
    reg = await client.post(
        "/api/auth/register",
        json={
            "email": email,
            "full_name": full_name,
            "password": password,
            "pdn_consent": True,
            "marketing_consent": False,
        },
    )
    assert reg.status_code == 201, reg.text
    login = await client.post("/api/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200, login.text
    return login.json()


@pytest.mark.integration
@allure.feature("Auth Flows & Security")
class TestAuthIntegration:
    @allure.id("TC-AUTH-001")
    async def test_register_152fz_and_mass_assignment_blocked(
        self, api_client: httpx.AsyncClient
    ) -> None:
        # 152-ФЗ: missing consent rejected
        no_consent = await api_client.post(
            "/api/auth/register",
            json={
                "email": "noconsent@fingate.ru",
                "full_name": "Без Согласия",
                "password": STRONG_PW,
                "pdn_consent": False,
                "marketing_consent": False,
            },
        )
        assert no_consent.status_code == 422

        # Mass assignment attempt rejected
        mass_assign = await api_client.post(
            "/api/auth/register",
            json={
                "email": "hacker@fingate.ru",
                "full_name": "Хакер",
                "password": STRONG_PW,
                "pdn_consent": True,
                "role": "Admin",
            },
        )
        assert mass_assign.status_code == 422

        # Valid registration defaults strictly to Client
        ok = await api_client.post(
            "/api/auth/register",
            json={
                "email": "client1@fingate.ru",
                "full_name": "Иван Петров",
                "password": STRONG_PW,
                "pdn_consent": True,
                "marketing_consent": False,
            },
        )
        assert ok.status_code == 201
        assert ok.json()["role"] == "Client"

    @allure.id("TC-AUTH-007")
    @allure.id("TC-AUTH-022")
    async def test_login_cookies_and_security_headers(self, api_client: httpx.AsyncClient) -> None:
        await api_client.post(
            "/api/auth/register",
            json={
                "email": "cookie@fingate.ru",
                "full_name": "Куки Тест",
                "password": STRONG_PW,
                "pdn_consent": True,
                "marketing_consent": False,
            },
        )
        resp = await api_client.post(
            "/api/auth/login",
            json={"email": "cookie@fingate.ru", "password": STRONG_PW},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert "access_token" not in body
        assert "refresh_token" not in body
        set_cookies = resp.headers.get_list("set-cookie")
        joined = "\n".join(set_cookies).lower()
        assert "fg_access=" in joined
        assert "fg_refresh=" in joined
        assert "httponly" in joined
        assert "samesite=strict" in joined
        assert resp.headers.get("x-frame-options") == "DENY"
        assert resp.headers.get("x-content-type-options") == "nosniff"
        assert "no-store" in resp.headers.get("cache-control", "").lower()

    @allure.id("TC-AUTH-010")
    async def test_csrf_required_for_state_changing_endpoints(
        self, api_client: httpx.AsyncClient
    ) -> None:
        await register_and_login(api_client, "csrf@fingate.ru")
        no_csrf = await api_client.post(
            "/api/operations",
            json={
                "recipient_account": "40817810000000001234",
                "amount": "100.00",
                "currency": "RUB",
            },
        )
        assert no_csrf.status_code == 403

        bad_csrf = await api_client.post(
            "/api/operations",
            headers={"X-CSRF-Token": "forged-csrf"},
            json={
                "recipient_account": "40817810000000001234",
                "amount": "100.00",
                "currency": "RUB",
            },
        )
        assert bad_csrf.status_code == 403

    @allure.id("TC-AUTH-011")
    async def test_bruteforce_lockout_and_clock_unlock(
        self, api_client: httpx.AsyncClient, test_clock: MutableTestClock
    ) -> None:
        await api_client.post(
            "/api/auth/register",
            json={
                "email": "lock@fingate.ru",
                "full_name": "Блок Тест",
                "password": STRONG_PW,
                "pdn_consent": True,
                "marketing_consent": False,
            },
        )
        for attempt in range(4):
            bad = await api_client.post(
                "/api/auth/login",
                json={"email": "lock@fingate.ru", "password": f"WrongPass{attempt}!"},
            )
            assert bad.status_code == 401

        # 5th attempt triggers lockout (423 + Retry-After)
        fifth = await api_client.post(
            "/api/auth/login",
            json={"email": "lock@fingate.ru", "password": "WrongPass4!"},
        )
        assert fifth.status_code == 423
        assert int(fifth.headers["Retry-After"]) >= 1

        # Even valid password rejected while locked
        still_locked = await api_client.post(
            "/api/auth/login",
            json={"email": "lock@fingate.ru", "password": STRONG_PW},
        )
        assert still_locked.status_code == 423

        # 1s before unlock still locked
        test_clock.advance(299)
        before_unlock = await api_client.post(
            "/api/auth/login",
            json={"email": "lock@fingate.ru", "password": STRONG_PW},
        )
        assert before_unlock.status_code == 423

        # At exact unlock boundary -> succeeds
        test_clock.advance(1)
        unlocked = await api_client.post(
            "/api/auth/login",
            json={"email": "lock@fingate.ru", "password": STRONG_PW},
        )
        assert unlocked.status_code == 200

    @allure.id("TC-AUTH-012")
    @allure.id("TC-AUTH-014")
    async def test_refresh_rotation_reuse_detection_and_logout_revocation(
        self,
        test_settings: Settings,
        test_clock: MutableTestClock,
        clean_db: async_sessionmaker[AsyncSession],
    ) -> None:
        app = create_app(settings=test_settings, clock=test_clock, session_factory=clean_db)
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as c1:
            await register_and_login(c1, "reuse@fingate.ru")
            old_refresh = c1.cookies["fg_refresh"]
            old_csrf = c1.cookies["fg_csrf"]

            ref = await c1.post("/api/auth/refresh", headers={"X-CSRF-Token": old_csrf})
            assert ref.status_code == 200
            new_refresh = c1.cookies["fg_refresh"]
            assert new_refresh != old_refresh

            # Legit client accesses /me
            me_ok = await c1.get("/api/auth/me")
            assert me_ok.status_code == 200

            # Attacker replays stolen old refresh token
            async with httpx.AsyncClient(
                transport=transport, base_url="http://127.0.0.1:8000"
            ) as attacker:
                attacker.cookies.set("fg_refresh", old_refresh)
                attacker.cookies.set("fg_csrf", old_csrf)
                replay = await attacker.post(
                    "/api/auth/refresh", headers={"X-CSRF-Token": old_csrf}
                )
                assert replay.status_code == 401
                assert replay.json()["error"]["code"] == "TOKEN_REUSE_DETECTED"

            # Entire token family burned -> legit client's refresh also rejected!
            burned = await c1.post("/api/auth/refresh", headers=csrf_headers(c1))
            assert burned.status_code == 401

        async with clean_db() as session:
            alerts = (
                (
                    await session.execute(
                        select(AuditLogModel).where(
                            AuditLogModel.event_type == "TOKEN_REUSE_DETECTED"
                        )
                    )
                )
                .scalars()
                .all()
            )
            assert len(alerts) == 1
            assert alerts[0].outcome == "ALERT"

        # Verify logout blacklists access_jti immediately
        async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as c2:
            await register_and_login(c2, "logout@fingate.ru")
            captured_access = c2.cookies["fg_access"]
            out = await c2.post("/api/auth/logout", headers=csrf_headers(c2))
            assert out.status_code == 200

            c2.cookies.set("fg_access", captured_access)
            after_logout = await c2.get("/api/auth/me")
            assert after_logout.status_code == 401

    @allure.id("TC-AUTH-013")
    async def test_concurrent_refresh_race_condition_atomic(
        self,
        test_settings: Settings,
        test_clock: MutableTestClock,
        clean_db: async_sessionmaker[AsyncSession],
    ) -> None:
        app = create_app(settings=test_settings, clock=test_clock, session_factory=clean_db)
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://127.0.0.1:8000"
        ) as seed_client:
            await register_and_login(seed_client, "race@fingate.ru")
            shared_refresh = seed_client.cookies["fg_refresh"]
            shared_csrf = seed_client.cookies["fg_csrf"]

        async def do_refresh() -> int:
            async with httpx.AsyncClient(
                transport=transport, base_url="http://127.0.0.1:8000"
            ) as c:
                c.cookies.set("fg_refresh", shared_refresh)
                c.cookies.set("fg_csrf", shared_csrf)
                r = await c.post("/api/auth/refresh", headers={"X-CSRF-Token": shared_csrf})
                return r.status_code

        statuses = await asyncio.gather(do_refresh(), do_refresh())
        assert sorted(statuses) == [200, 401]

    @allure.id("TC-AUTH-015")
    @allure.id("TC-AUTH-016")
    async def test_sessions_list_revoke_and_bola_isolation(
        self,
        test_settings: Settings,
        test_clock: MutableTestClock,
        clean_db: async_sessionmaker[AsyncSession],
    ) -> None:
        app = create_app(settings=test_settings, clock=test_clock, session_factory=clean_db)
        transport = httpx.ASGITransport(app=app)
        async with (
            httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as s1,
            httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as s2,
            httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as other,
        ):
            await register_and_login(s1, "multi@fingate.ru")
            await s2.post(
                "/api/auth/login",
                json={"email": "multi@fingate.ru", "password": STRONG_PW},
                headers={"User-Agent": "SecondDevice/1.0"},
            )
            await register_and_login(other, "stranger@fingate.ru")

            listed = await s1.get("/api/sessions")
            assert listed.status_code == 200
            items = listed.json()
            assert len(items) == 2
            other_session_id = next(item["id"] for item in items if not item["is_current"])

            # Stranger cannot revoke another user's session (BOLA)
            bola = await other.delete(
                f"/api/sessions/{other_session_id}", headers=csrf_headers(other)
            )
            assert bola.status_code == 404

            # Owner revokes second session
            rev = await s1.delete(f"/api/sessions/{other_session_id}", headers=csrf_headers(s1))
            assert rev.status_code == 200

            # Second session loses access immediately
            s2_me = await s2.get("/api/auth/me")
            assert s2_me.status_code == 401

    @allure.id("TC-AUTH-017")
    async def test_mfa_totp_and_single_use_recovery_code(
        self, api_client: httpx.AsyncClient
    ) -> None:
        await register_and_login(api_client, "mfa@fingate.ru")
        setup = await api_client.post("/api/auth/mfa/setup", headers=csrf_headers(api_client))
        assert setup.status_code == 200
        secret = setup.json()["secret"]

        confirm = await api_client.post(
            "/api/auth/mfa/confirm",
            headers=csrf_headers(api_client),
            json={"code": TOTP(secret).now()},
        )
        assert confirm.status_code == 200
        recovery_codes = confirm.json()["recovery_codes"]
        assert len(recovery_codes) == 8

        await api_client.post("/api/auth/logout", headers=csrf_headers(api_client))

        # Login now enters MFA_CHALLENGE
        challenge = await api_client.post(
            "/api/auth/login",
            json={"email": "mfa@fingate.ru", "password": STRONG_PW},
        )
        assert challenge.status_code == 200
        assert challenge.json()["mfa_required"] is True

        # Protected endpoints still blocked before MFA completion
        assert (await api_client.get("/api/auth/me")).status_code == 401

        # Verify with recovery code
        used_code = recovery_codes[0]
        verify_rec = await api_client.post(
            "/api/auth/mfa/verify",
            headers=csrf_headers(api_client),
            json={"code": used_code},
        )
        assert verify_rec.status_code == 200
        assert verify_rec.json()["mfa_required"] is False
        assert (await api_client.get("/api/auth/me")).status_code == 200

        # Re-login and try reusing the same recovery code -> rejected
        await api_client.post("/api/auth/logout", headers=csrf_headers(api_client))
        await api_client.post(
            "/api/auth/login",
            json={"email": "mfa@fingate.ru", "password": STRONG_PW},
        )
        reuse_rec = await api_client.post(
            "/api/auth/mfa/verify",
            headers=csrf_headers(api_client),
            json={"code": used_code},
        )
        assert reuse_rec.status_code == 401
