from __future__ import annotations

from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.rbac.constants import PermissionCode, RoleCode


class StrictInputModel(BaseModel):
    """Base strict DTO rejecting unknown input fields."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class QaIntegrationPoint(BaseModel):
    """Architectural integration seam around the authorization module."""

    layer: str
    component: str
    contract: str
    protects: str


class QaScenarioItem(BaseModel):
    """End-to-end test scenario linking user flow and integration points."""

    id: str
    title: str
    actor: str
    linked_cases: list[str]
    integration_points: str
    summary: str


class QaTestCaseItem(BaseModel):
    """Atomic test case specification with design technique and level."""

    id: str
    requirement_id: str
    technique: str
    level: str
    title: str


class QaDatasetItem(BaseModel):
    """Structured Data-Driven dataset loaded from tests/datasets/."""

    id: str
    filename: str
    title: str
    technique: str
    cases_count: int
    preview_rows: list[dict[str, Any]]


class QaMetricsSummary(BaseModel):
    """Verification pyramid and latest test protocol metrics."""

    total_scenarios: int
    total_cases: int
    total_dataset_rows: int
    target_coverage_pct: int
    observed_tests_passed: int | None
    observed_tests_total: int | None
    observed_duration_sec: float | None
    observed_coverage_pct: float | None
    junit_xml_available: bool
    allure_report_available: bool


class QaOverviewResponse(BaseModel):
    """Full QA Workbench summary for Topic 2 evaluation."""

    integration_points: list[QaIntegrationPoint]
    scenarios: list[QaScenarioItem]
    test_cases: list[QaTestCaseItem]
    datasets: list[QaDatasetItem]
    metrics: QaMetricsSummary


class EvaluatePolicyRequest(StrictInputModel):
    """Stateless live policy evaluation input for the interactive QA workbench."""

    mode: Literal["password", "rbac", "step_up"]
    password: str | None = Field(default=None, max_length=128)
    role: RoleCode | None = None
    permission: PermissionCode | None = None
    transfer_rail: Literal["BANK", "CRYPTO"] = "BANK"
    currency: Literal["RUB", "USD", "EUR", "USDT", "BTC", "ETH"] = "RUB"
    amount: Decimal | None = Field(default=None, gt=Decimal("0"), max_digits=18, decimal_places=6)

    @model_validator(mode="after")
    def validate_mode_inputs(self) -> EvaluatePolicyRequest:
        if self.mode == "password" and self.password is None:
            raise ValueError("password is required for mode='password'")
        if self.mode == "rbac" and (self.role is None or self.permission is None):
            raise ValueError("role and permission are required for mode='rbac'")
        if self.mode == "step_up" and self.amount is None:
            raise ValueError("amount is required for mode='step_up'")
        return self


class EvaluatePolicyResponse(BaseModel):
    """Live policy check result comparing actual domain engine verdict."""

    mode: str
    passed: bool
    summary: str
    details: dict[str, Any]
