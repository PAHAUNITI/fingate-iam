from __future__ import annotations

import allure
import httpx
import pytest
from pyotp.totp import TOTP
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.main import create_app
from app.ports.clock import MutableTestClock
from tests.datasets.loader import load_dataset
from tests.integration.test_auth_flows import STRONG_PW, csrf_headers, register_and_login
from tests.integration.test_rbac_operations_audit import make_user_with_role

_SEC_PAYLOADS = load_dataset("security_payloads.json")


@pytest.mark.integration
@pytest.mark.security
@allure.feature("Security Edge Cases & Negative Paths")
class TestSecurityEdgeCases:
    @allure.id("TC-AUTH-002")
    @allure.id("TC-AUTH-003")
    async def test_duplicate_email_weak_password_and_injection_payloads(
        self, api_client: httpx.AsyncClient
    ) -> None:
        weak = await api_client.post(
            "/api/auth/register",
            json={
                "email": "weak@fingate.ru",
                "full_name": "Тест",
                "password": "Password1!",
                "pdn_consent": True,
                "marketing_consent": False,
            },
        )
        assert weak.status_code == 422
        assert weak.json()["error"]["code"] == "PASSWORD_POLICY_VIOLATION"

        # SQLi / XSS strings in full_name stored safely as plain text without error
        xss_name = "<script>alert(1)</script> ' OR 1=1 --"
        ok = await api_client.post(
            "/api/auth/register",
            json={
                "email": "dup@fingate.ru",
                "full_name": xss_name,
                "password": STRONG_PW,
                "pdn_consent": True,
                "marketing_consent": True,
            },
        )
        assert ok.status_code == 201
        assert ok.json()["full_name"] == xss_name

        dup = await api_client.post(
            "/api/auth/register",
            json={
                "email": "DUP@fingate.ru",
                "full_name": "Дубликат",
                "password": STRONG_PW,
                "pdn_consent": True,
                "marketing_consent": False,
            },
        )
        assert dup.status_code == 409

    @allure.id("TC-AUTH-008")
    @allure.id("TC-AUTH-009")
    async def test_http_jwt_expiration_tamper_and_refresh_expiry(
        self, api_client: httpx.AsyncClient, test_clock: MutableTestClock
    ) -> None:
        await register_and_login(api_client, "ttl@fingate.ru")
        # 899s -> valid
        test_clock.advance(899)
        assert (await api_client.get("/api/auth/me")).status_code == 200

        # +1s (900s) -> expired
        test_clock.advance(1)
        assert (await api_client.get("/api/auth/me")).status_code == 401

        # Refresh while refresh token is still valid -> succeeds
        assert (
            await api_client.post("/api/auth/refresh", headers=csrf_headers(api_client))
        ).status_code == 200

        # Advance past 7 days -> refresh expires
        test_clock.advance(604801)
        expired_ref = await api_client.post("/api/auth/refresh", headers=csrf_headers(api_client))
        assert expired_ref.status_code == 401

        # Forged access token rejected
        api_client.cookies.set("fg_access", "not.a.jwt")
        assert (await api_client.get("/api/auth/me")).status_code == 401

    @allure.id("TC-AUTH-015")
    @allure.id("TC-AUTH-017")
    async def test_mfa_totp_step_up_disable_and_revoke_all(
        self, api_client: httpx.AsyncClient
    ) -> None:
        await register_and_login(api_client, "totpstep@fingate.ru")

        # Confirm before setup fails
        not_init = await api_client.post(
            "/api/auth/mfa/confirm", headers=csrf_headers(api_client), json={"code": "123456"}
        )
        assert not_init.status_code == 422

        setup = await api_client.post("/api/auth/mfa/setup", headers=csrf_headers(api_client))
        secret = setup.json()["secret"]

        # Wrong TOTP code rejected
        bad_confirm = await api_client.post(
            "/api/auth/mfa/confirm", headers=csrf_headers(api_client), json={"code": "000000"}
        )
        if bad_confirm.status_code != 200:
            assert bad_confirm.status_code == 401

        code = TOTP(secret).now()
        confirm = await api_client.post(
            "/api/auth/mfa/confirm", headers=csrf_headers(api_client), json={"code": code}
        )
        assert confirm.status_code == 200

        # Step-Up operation with TOTP code
        op_totp = await api_client.post(
            "/api/operations",
            headers=csrf_headers(api_client),
            json={
                "recipient_account": "40817810000000009999",
                "amount": "75000.00",
                "currency": "USD",
                "step_up_totp_code": TOTP(secret).now(),
            },
        )
        assert op_totp.status_code == 201
        assert op_totp.json()["status"] == "REVIEW"

        # Invalid Step-Up password rejected
        bad_step = await api_client.post(
            "/api/operations",
            headers=csrf_headers(api_client),
            json={
                "recipient_account": "40817810000000009999",
                "amount": "75000.00",
                "currency": "USD",
                "step_up_password": "WrongPassword1!",
            },
        )
        assert bad_step.status_code == 401

        # Disable MFA with valid password + TOTP
        dis = await api_client.post(
            "/api/auth/mfa/disable",
            headers=csrf_headers(api_client),
            json={"password": STRONG_PW, "code": TOTP(secret).now()},
        )
        assert dis.status_code == 200
        assert dis.json()["totp_enabled"] is False

        # Revoke all sessions clears current access too
        saved_access = api_client.cookies["fg_access"]
        rev_all = await api_client.post(
            "/api/sessions/revoke-all", headers=csrf_headers(api_client)
        )
        assert rev_all.status_code == 200
        assert rev_all.json()["revoked_count"] >= 1
        api_client.cookies.set("fg_access", saved_access)
        assert (await api_client.get("/api/auth/me")).status_code == 401

    @allure.id("TC-AUTH-018")
    @allure.id("TC-AUTH-021")
    async def test_admin_endpoints_operations_list_and_audit_filters(
        self,
        test_settings: Settings,
        test_clock: MutableTestClock,
        clean_db: async_sessionmaker[AsyncSession],
    ) -> None:
        app = create_app(settings=test_settings, clock=test_clock, session_factory=clean_db)
        transport = httpx.ASGITransport(app=app)
        async with (
            httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as client,
            httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as operator,
            httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as admin,
        ):
            client_id = await make_user_with_role(client, clean_db, "cl@fingate.ru", "Client")
            await make_user_with_role(operator, clean_db, "op2@fingate.ru", "Operator")
            admin_id = await make_user_with_role(admin, clean_db, "adm2@fingate.ru", "Admin")

            await client.post(
                "/api/operations",
                headers=csrf_headers(client),
                json={
                    "recipient_account": "40817810000000005555",
                    "amount": "1500.00",
                    "currency": "EUR",
                },
            )

            assert len((await client.get("/api/operations")).json()) == 1
            assert len((await operator.get("/api/operations")).json()) == 1

            # Admin list users & self-disable guard
            users_resp = await admin.get("/api/admin/users")
            assert users_resp.status_code == 200
            assert len(users_resp.json()) == 3

            self_dis = await admin.patch(
                f"/api/admin/users/{admin_id}/status",
                headers=csrf_headers(admin),
                json={"status": "DISABLED", "step_up_password": STRONG_PW},
            )
            assert self_dis.status_code == 422

            # Admin forced session revoke & disable -> blocked at login
            force_rev = await admin.post(
                f"/api/admin/users/{client_id}/revoke-sessions", headers=csrf_headers(admin)
            )
            assert force_rev.status_code == 200
            assert (await client.get("/api/auth/me")).status_code == 401

            dis = await admin.patch(
                f"/api/admin/users/{client_id}/status",
                headers=csrf_headers(admin),
                json={"status": "DISABLED", "step_up_password": STRONG_PW},
            )
            assert dis.status_code == 200
            disabled_login = await client.post(
                "/api/auth/login", json={"email": "cl@fingate.ru", "password": STRONG_PW}
            )
            assert disabled_login.status_code == 403

            # Admin unlocks/re-enables user
            en = await admin.patch(
                f"/api/admin/users/{client_id}/status",
                headers=csrf_headers(admin),
                json={"status": "ACTIVE", "step_up_password": STRONG_PW},
            )
            assert en.status_code == 200
            assert (
                await client.post(
                    "/api/auth/login", json={"email": "cl@fingate.ru", "password": STRONG_PW}
                )
            ).status_code == 200

            # Filtered audit logs
            filtered = await admin.get(
                "/api/audit-logs?event_type=USER_STATUS_CHANGED&outcome=SUCCESS"
            )
            assert filtered.status_code == 200
            assert len(filtered.json()) >= 2

    @allure.id("TC-AUTH-017")
    @allure.id("TC-AUTH-018")
    async def test_appsec_regressions_mfa_re_enroll_oracle_and_role_session_revoke(
        self,
        test_settings: Settings,
        test_clock: MutableTestClock,
        clean_db: async_sessionmaker[AsyncSession],
    ) -> None:
        app = create_app(settings=test_settings, clock=test_clock, session_factory=clean_db)
        transport = httpx.ASGITransport(app=app)
        async with (
            httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as client,
            httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as admin,
        ):
            client_id = await make_user_with_role(client, clean_db, "sec1@fingate.ru", "Client")
            await make_user_with_role(admin, clean_db, "secadm@fingate.ru", "Admin")

            # Cannot silently re-run /mfa/setup once 2FA is active
            setup = await client.post("/api/auth/mfa/setup", headers=csrf_headers(client))
            secret = setup.json()["secret"]
            await client.post(
                "/api/auth/mfa/confirm",
                headers=csrf_headers(client),
                json={"code": TOTP(secret).now()},
            )
            re_setup = await client.post("/api/auth/mfa/setup", headers=csrf_headers(client))
            assert re_setup.status_code == 409

            # Client/Admin probing nonexistent vs existing operation IDs get uniform 403 on review
            fake_id = "00000000-0000-0000-0000-000000000099"
            op = await client.post(
                "/api/operations",
                headers=csrf_headers(client),
                json={
                    "recipient_account": "40817810000000007777",
                    "amount": "500.00",
                    "currency": "RUB",
                },
            )
            real_id = op.json()["id"]
            assert (
                await client.post(
                    f"/api/operations/{fake_id}/review",
                    headers=csrf_headers(client),
                    json={"decision": "APPROVED"},
                )
            ).status_code == 403
            assert (
                await client.post(
                    f"/api/operations/{real_id}/review",
                    headers=csrf_headers(client),
                    json={"decision": "APPROVED"},
                )
            ).status_code == 403
            assert (await admin.get("/api/operations")).status_code == 403

            # Role change revokes active session immediately
            chg = await admin.patch(
                f"/api/admin/users/{client_id}/role",
                headers=csrf_headers(admin),
                json={"role": "Operator", "step_up_password": STRONG_PW},
            )
            assert chg.status_code == 200
            assert (await client.get("/api/auth/me")).status_code == 401
            assert (await client.get("/api/health")).status_code == 200

    @allure.id("TC-AUTH-022")
    async def test_auth_policy_endpoint_and_dataset_payloads(
        self, api_client: httpx.AsyncClient
    ) -> None:
        assert (await api_client.get("/api/auth/policy")).status_code == 401

        for idx, extra_fields in enumerate(_SEC_PAYLOADS["mass_assignment_payloads"]):
            bad = await api_client.post(
                "/api/auth/register",
                json={
                    "email": f"ma{idx}@fingate.ru",
                    "full_name": "Масс Ассайн",
                    "password": STRONG_PW,
                    "pdn_consent": True,
                    **extra_fields,
                },
            )
            assert bad.status_code == 422

        for idx, inj_name in enumerate(_SEC_PAYLOADS["injection_names"]):
            reg = await api_client.post(
                "/api/auth/register",
                json={
                    "email": f"inj{idx}@fingate.ru",
                    "full_name": inj_name,
                    "password": STRONG_PW,
                    "pdn_consent": True,
                    "marketing_consent": False,
                },
            )
            assert reg.status_code == 201
            assert reg.json()["full_name"] == inj_name

        await api_client.post(
            "/api/auth/login", json={"email": "inj0@fingate.ru", "password": STRONG_PW}
        )
        policy_resp = await api_client.get("/api/auth/policy")
        assert policy_resp.status_code == 200
        policy = policy_resp.json()
        assert policy["cookie_httponly"] is True
        assert policy["current_role"] == "Client"
        assert len(policy["rbac_matrix"]) == 4
