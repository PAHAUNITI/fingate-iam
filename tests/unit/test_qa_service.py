from __future__ import annotations

from decimal import Decimal

import allure
import pytest

from app.core.config import Settings
from app.modules.qa.schemas import EvaluatePolicyRequest
from app.modules.qa.service import QaWorkbenchService
from app.modules.rbac.constants import PermissionCode, RoleCode


def _dummy_settings() -> Settings:
    return Settings(
        APP_ENV="test",
        DATABASE_URL="postgresql+asyncpg://u:p@127.0.0.1:5432/db",
        JWT_SECRET_KEY="a1b2c3d4e5f6g7h8i9j0k1l2m3n4o5p6",
    )


@pytest.mark.unit
@allure.feature("QA Workbench & Test Design Datasets")
class TestQaWorkbenchService:
    @allure.id("TC-QA-001")
    def test_overview_exposes_scenarios_cases_integration_and_datasets(self) -> None:
        service = QaWorkbenchService()
        overview = service.build_overview(_dummy_settings())

        assert len(overview.scenarios) == 6
        assert len(overview.test_cases) >= 22
        assert len(overview.integration_points) >= 5
        dataset_ids = {item.id for item in overview.datasets}
        assert {"password_bva", "rbac_decision", "step_up_bva", "security_payloads"} <= dataset_ids
        assert overview.metrics.total_cases == len(overview.test_cases)
        assert overview.metrics.total_scenarios == 6

    @allure.id("TC-QA-002")
    def test_evaluate_password_policy_matches_bva_boundaries(self) -> None:
        service = QaWorkbenchService()
        settings = _dummy_settings()

        too_short = service.evaluate_policy(
            EvaluatePolicyRequest(mode="password", password="Aa1!aaa"),
            settings,
        )
        assert too_short.passed is False
        assert "TOO_SHORT" in too_short.details["violations"]

        valid = service.evaluate_policy(
            EvaluatePolicyRequest(mode="password", password="Aa1!aaaa"),
            settings,
        )
        assert valid.passed is True
        assert valid.details["violations"] == []

    @allure.id("TC-QA-003")
    def test_evaluate_rbac_and_step_up_decision_rules(self) -> None:
        service = QaWorkbenchService()
        settings = _dummy_settings()

        allowed = service.evaluate_policy(
            EvaluatePolicyRequest(
                mode="rbac",
                role=RoleCode.COMPLIANCE,
                permission=PermissionCode.AUDIT_READ,
            ),
            settings,
        )
        assert allowed.passed is True

        denied = service.evaluate_policy(
            EvaluatePolicyRequest(
                mode="rbac",
                role=RoleCode.OPERATOR,
                permission=PermissionCode.AUDIT_READ,
            ),
            settings,
        )
        assert denied.passed is False

        below = service.evaluate_policy(
            EvaluatePolicyRequest(
                mode="step_up",
                transfer_rail="BANK",
                currency="RUB",
                amount=Decimal("49999.99"),
            ),
            settings,
        )
        assert below.passed is True
        assert below.details["requires_step_up"] is False
        assert below.details["resulting_status"] == "PENDING"

        at_threshold = service.evaluate_policy(
            EvaluatePolicyRequest(
                mode="step_up",
                transfer_rail="BANK",
                currency="RUB",
                amount=Decimal("50000.00"),
            ),
            settings,
        )
        assert at_threshold.passed is True
        assert at_threshold.details["requires_step_up"] is True
        assert at_threshold.details["resulting_status"] == "REVIEW"
