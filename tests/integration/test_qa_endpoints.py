from __future__ import annotations

import allure
import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from tests.integration.test_rbac_operations_audit import csrf_headers, make_user_with_role


@pytest.mark.integration
@allure.feature("QA Workbench API Security")
class TestQaWorkbenchEndpoints:
    @allure.id("TC-QA-004")
    async def test_qa_overview_requires_auth_and_returns_datasets(
        self,
        api_client: httpx.AsyncClient,
        clean_db: async_sessionmaker[AsyncSession],
    ) -> None:
        anon_res = await api_client.get("/api/qa/overview")
        assert anon_res.status_code == 401

        await make_user_with_role(api_client, clean_db, "qauser@fingate.ru", "Client")
        ok_res = await api_client.get("/api/qa/overview")
        assert ok_res.status_code == 200
        body = ok_res.json()
        assert len(body["scenarios"]) == 6
        assert any(ds["id"] == "password_bva" for ds in body["datasets"])
        assert any(ds["id"] == "rbac_decision" for ds in body["datasets"])

    @allure.id("TC-QA-005")
    async def test_qa_evaluate_enforces_csrf_and_evaluates_policies(
        self,
        api_client: httpx.AsyncClient,
        clean_db: async_sessionmaker[AsyncSession],
    ) -> None:
        await make_user_with_role(api_client, clean_db, "qaeval@fingate.ru", "Operator")

        no_csrf = await api_client.post(
            "/api/qa/evaluate",
            json={"mode": "password", "password": "Aa1!aaaa"},
        )
        assert no_csrf.status_code == 403

        eval_pw = await api_client.post(
            "/api/qa/evaluate",
            headers=csrf_headers(api_client),
            json={"mode": "password", "password": "Password1!"},
        )
        assert eval_pw.status_code == 200
        assert eval_pw.json()["passed"] is False
        assert "COMMON_WEAK_PASSWORD" in eval_pw.json()["details"]["violations"]

        extra_field = await api_client.post(
            "/api/qa/evaluate",
            headers=csrf_headers(api_client),
            json={"mode": "password", "password": "Aa1!aaaa", "role": "Admin", "hack": True},
        )
        assert extra_field.status_code == 422
