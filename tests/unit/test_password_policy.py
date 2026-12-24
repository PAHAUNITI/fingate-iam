from __future__ import annotations

import allure
import pytest
from tests.datasets.loader import load_dataset

from app.modules.auth.password_policy import PasswordPolicy

_PW_DATASET = load_dataset("password_bva.json")


@pytest.mark.unit
@allure.feature("Auth / Password Policy")
class TestPasswordPolicy:
    @allure.id("TC-AUTH-002")
    @pytest.mark.parametrize(
        "case",
        _PW_DATASET["length_boundaries"],
        ids=lambda c: str(c["id"]),
    )
    def test_password_length_boundaries(self, case: dict[str, object]) -> None:
        result = PasswordPolicy.evaluate(str(case["password"]))
        assert result.valid is bool(case["expected_valid"])

    @allure.id("TC-AUTH-003")
    @pytest.mark.parametrize(
        "case",
        _PW_DATASET["complexity_and_weak"],
        ids=lambda c: str(c["id"]),
    )
    def test_password_complexity_and_weak_list(self, case: dict[str, object]) -> None:
        result = PasswordPolicy.evaluate(str(case["password"]))
        assert result.valid is False
        assert str(case["expected_violation"]) in result.violations

    @allure.id("TC-AUTH-001")
    def test_strong_password_gets_high_score(self) -> None:
        result = PasswordPolicy.evaluate("V@ultFinGate#2026!")
        assert result.valid is True
        assert result.violations == ()
        assert result.strength_score >= 4
