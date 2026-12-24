from __future__ import annotations

import allure
import httpx
import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.db.models import AuditLogModel, RoleModel, UserModel
from app.main import create_app
from app.ports.clock import MutableTestClock

STRONG_PW = "V@ultFinGate#2026!"


def csrf_headers(client: httpx.AsyncClient) -> dict[str, str]:
    return {"X-CSRF-Token": client.cookies.get("fg_csrf") or ""}


async def make_user_with_role(
    client: httpx.AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
    email: str,
    role_code: str,
) -> str:
    reg = await client.post(
        "/api/auth/register",
        json={
            "email": email,
            "full_name": f"Тест {role_code}",
            "password": STRONG_PW,
            "pdn_consent": True,
            "marketing_consent": False,
        },
    )
    assert reg.status_code == 201, reg.text
    user_id = reg.json()["id"]
    if role_code != "Client":
        async with session_factory() as session:
            role_id = await session.scalar(select(RoleModel.id).where(RoleModel.code == role_code))
            user = await session.scalar(select(UserModel).where(UserModel.email == email))
            assert role_id is not None and user is not None
            user.role_id = role_id
            await session.commit()
    login = await client.post("/api/auth/login", json={"email": email, "password": STRONG_PW})
    assert login.status_code == 200
    return user_id


@pytest.mark.integration
@allure.feature("RBAC, Operations & Immutable Audit")
class TestRbacOperationsAndAudit:
    @allure.id("TC-AUTH-018")
    @allure.id("TC-AUTH-019")
    @allure.id("TC-AUTH-020")
    async def test_operations_step_up_bola_and_role_separation(
        self,
        test_settings: Settings,
        test_clock: MutableTestClock,
        clean_db: async_sessionmaker[AsyncSession],
    ) -> None:
        app = create_app(settings=test_settings, clock=test_clock, session_factory=clean_db)
        transport = httpx.ASGITransport(app=app)
        async with (
            httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as client1,
            httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as client2,
            httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as operator,
            httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as compliance,
            httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as admin,
        ):
            await make_user_with_role(client1, clean_db, "c1@fingate.ru", "Client")
            await make_user_with_role(client2, clean_db, "c2@fingate.ru", "Client")
            await make_user_with_role(operator, clean_db, "op@fingate.ru", "Operator")
            await make_user_with_role(compliance, clean_db, "comp@fingate.ru", "Compliance")
            admin_id = await make_user_with_role(admin, clean_db, "adm@fingate.ru", "Admin")

            # BVA 49999.99 -> PENDING without Step-Up
            std_op = await client1.post(
                "/api/operations",
                headers=csrf_headers(client1),
                json={
                    "recipient_account": "40817810000000001111",
                    "amount": "49999.99",
                    "currency": "RUB",
                },
            )
            assert std_op.status_code == 201
            std_id = std_op.json()["id"]
            assert std_op.json()["status"] == "PENDING"

            # BVA 50000.00 without Step-Up -> 403 STEP_UP_REQUIRED
            no_step_up = await client1.post(
                "/api/operations",
                headers=csrf_headers(client1),
                json={
                    "recipient_account": "40817810000000002222",
                    "amount": "50000.00",
                    "currency": "RUB",
                },
            )
            assert no_step_up.status_code == 403
            assert no_step_up.json()["error"]["code"] == "STEP_UP_REQUIRED"

            # BVA 50000.00 with Step-Up password -> REVIEW
            flagged_op = await client1.post(
                "/api/operations",
                headers=csrf_headers(client1),
                json={
                    "recipient_account": "40817810000000002222",
                    "amount": "50000.00",
                    "currency": "RUB",
                    "step_up_password": STRONG_PW,
                },
            )
            assert flagged_op.status_code == 201
            flagged_id = flagged_op.json()["id"]
            assert flagged_op.json()["status"] == "REVIEW"

            # BOLA: client2 cannot read client1's operation
            assert (await client2.get(f"/api/operations/{std_id}")).status_code == 404

            # Operator can approve PENDING, cannot approve REVIEW
            op_ok = await operator.post(
                f"/api/operations/{std_id}/review",
                headers=csrf_headers(operator),
                json={"decision": "APPROVED", "review_note": "Standard verified"},
            )
            assert op_ok.status_code == 200
            assert op_ok.json()["status"] == "APPROVED"

            op_forbidden = await operator.post(
                f"/api/operations/{flagged_id}/review",
                headers=csrf_headers(operator),
                json={"decision": "APPROVED", "review_note": "Bypass AML"},
            )
            assert op_forbidden.status_code == 403

            # Compliance can approve REVIEW, cannot read/assign admin roles
            comp_ok = await compliance.post(
                f"/api/operations/{flagged_id}/review",
                headers=csrf_headers(compliance),
                json={"decision": "APPROVED", "review_note": "AML cleared"},
            )
            assert comp_ok.status_code == 200
            assert (await compliance.get("/api/audit-logs")).status_code == 200
            assert (await operator.get("/api/audit-logs")).status_code == 403
            assert (
                await compliance.patch(
                    f"/api/admin/users/{admin_id}/role",
                    headers=csrf_headers(compliance),
                    json={"role": "Client"},
                )
            ).status_code == 403

            # Admin role escalation requires Step-Up
            c2_id = (await client2.get("/api/auth/me")).json()["id"]
            role_no_step = await admin.patch(
                f"/api/admin/users/{c2_id}/role",
                headers=csrf_headers(admin),
                json={"role": "Operator"},
            )
            assert role_no_step.status_code == 403

            role_ok = await admin.patch(
                f"/api/admin/users/{c2_id}/role",
                headers=csrf_headers(admin),
                json={"role": "Operator", "step_up_password": STRONG_PW},
            )
            assert role_ok.status_code == 200
            assert role_ok.json()["role"] == "Operator"

            # Admin disables client1 -> existing token immediately rejected
            dis = await admin.patch(
                f"/api/admin/users/{std_op.json()['owner_user_id']}/status",
                headers=csrf_headers(admin),
                json={"status": "DISABLED", "step_up_password": STRONG_PW},
            )
            assert dis.status_code == 200
            assert (await client1.get("/api/auth/me")).status_code == 401

    @allure.id("TC-AUTH-021")
    async def test_audit_log_immutability_and_no_secret_leaks(
        self, api_client: httpx.AsyncClient, clean_db: async_sessionmaker[AsyncSession]
    ) -> None:
        await api_client.post(
            "/api/auth/register",
            json={
                "email": "audit@fingate.ru",
                "full_name": "Аудит Тест",
                "password": STRONG_PW,
                "pdn_consent": True,
                "marketing_consent": False,
            },
        )
        await api_client.post(
            "/api/auth/login",
            json={"email": "audit@fingate.ru", "password": STRONG_PW},
        )
        async with clean_db() as session:
            logs = (await session.execute(select(AuditLogModel))).scalars().all()
            assert len(logs) >= 2
            serialized = str([log.details for log in logs])
            assert STRONG_PW not in serialized

            # Least-privilege DB check: fingate_app cannot UPDATE or DELETE audit_logs
            with pytest.raises(Exception):
                await session.execute(text("DELETE FROM audit_logs"))
                await session.commit()

    @allure.id("TC-AUTH-023")
    async def test_crypto_transfer_rail_validation_step_up_and_bola(
        self,
        test_settings: Settings,
        test_clock: MutableTestClock,
        clean_db: async_sessionmaker[AsyncSession],
    ) -> None:
        app = create_app(settings=test_settings, clock=test_clock, session_factory=clean_db)
        transport = httpx.ASGITransport(app=app)
        evm_wallet = "0x71C7656EC7ab88b098defB751B7401B5f6d8976F"
        btc_wallet = "bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh"
        async with (
            httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as client1,
            httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as client2,
            httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as compliance,
        ):
            await make_user_with_role(client1, clean_db, "cr1@fingate.ru", "Client")
            await make_user_with_role(client2, clean_db, "cr2@fingate.ru", "Client")
            await make_user_with_role(compliance, clean_db, "crcomp@fingate.ru", "Compliance")

            # Mismatched currency BTC on BANK rail -> 422
            mismatch = await client1.post(
                "/api/operations",
                headers=csrf_headers(client1),
                json={
                    "transfer_rail": "BANK",
                    "recipient_account": "40817810000000001111",
                    "amount": "100.00",
                    "currency": "BTC",
                },
            )
            assert mismatch.status_code == 422

            # Invalid XSS / malformed wallet address on CRYPTO rail -> 422
            bad_wallet = await client1.post(
                "/api/operations",
                headers=csrf_headers(client1),
                json={
                    "transfer_rail": "CRYPTO",
                    "recipient_account": "<script>alert(1)</script>",
                    "amount": "100.00",
                    "currency": "USDT",
                },
            )
            assert bad_wallet.status_code == 422

            # CRYPTO below threshold (0.0099 BTC) -> PENDING without Step-Up
            std_crypto = await client1.post(
                "/api/operations",
                headers=csrf_headers(client1),
                json={
                    "transfer_rail": "CRYPTO",
                    "recipient_account": btc_wallet,
                    "amount": "0.0099",
                    "currency": "BTC",
                },
            )
            assert std_crypto.status_code == 201
            assert std_crypto.json()["transfer_rail"] == "CRYPTO"
            assert std_crypto.json()["status"] == "PENDING"

            # CRYPTO at threshold (500.00 USDT) without Step-Up -> 403 STEP_UP_REQUIRED
            no_step = await client1.post(
                "/api/operations",
                headers=csrf_headers(client1),
                json={
                    "transfer_rail": "CRYPTO",
                    "recipient_account": evm_wallet,
                    "amount": "500.00",
                    "currency": "USDT",
                },
            )
            assert no_step.status_code == 403
            assert no_step.json()["error"]["code"] == "STEP_UP_REQUIRED"

            # CRYPTO with Step-Up -> REVIEW -> BOLA 404 for stranger -> Compliance approves
            flagged = await client1.post(
                "/api/operations",
                headers=csrf_headers(client1),
                json={
                    "transfer_rail": "CRYPTO",
                    "recipient_account": evm_wallet,
                    "amount": "500.00",
                    "currency": "USDT",
                    "step_up_password": STRONG_PW,
                },
            )
            assert flagged.status_code == 201
            flagged_id = flagged.json()["id"]
            assert flagged.json()["status"] == "REVIEW"
            assert (await client2.get(f"/api/operations/{flagged_id}")).status_code == 404

            comp_ok = await compliance.post(
                f"/api/operations/{flagged_id}/review",
                headers=csrf_headers(compliance),
                json={"decision": "APPROVED", "review_note": "On-chain AML verified"},
            )
            assert comp_ok.status_code == 200
            assert comp_ok.json()["status"] == "APPROVED"
