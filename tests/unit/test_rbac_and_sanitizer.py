from __future__ import annotations

import uuid
from decimal import Decimal

import allure
import pytest
from tests.datasets.loader import load_dataset

from app.core.config import Settings
from app.core.sanitizer import REDACTED_VALUE, sanitize_dict
from app.modules.rbac.constants import AccountStatus, PermissionCode, RoleCode
from app.modules.rbac.policy import OperationPolicy, RbacPolicy

_RBAC_DATASET = load_dataset("rbac_decision_table.json")
_STEP_UP_DATASET = load_dataset("step_up_bva.json")


@pytest.mark.unit
@allure.feature("RBAC & Security Policies")
class TestRbacAndSanitizer:
    @allure.id("TC-AUTH-018")
    @pytest.mark.parametrize(
        "case",
        _RBAC_DATASET["role_permission_cases"],
        ids=lambda c: f"{c['role']}-{c['permission']}",
    )
    def test_rbac_separation_of_duties(self, case: dict[str, object]) -> None:
        role = RoleCode(str(case["role"]))
        perm = PermissionCode(str(case["permission"]))
        assert RbacPolicy.has_permission(role, perm) is bool(case["expected"])

    @allure.id("TC-AUTH-018")
    @pytest.mark.parametrize(
        "case",
        _RBAC_DATASET["account_status_cases"],
        ids=lambda c: str(c["status"]),
    )
    def test_account_status_gate(self, case: dict[str, object]) -> None:
        status = AccountStatus(str(case["status"]))
        assert RbacPolicy.is_account_active(status) is bool(case["expected_active"])

    @allure.id("TC-AUTH-020")
    @pytest.mark.parametrize(
        "case",
        _STEP_UP_DATASET["cases"],
        ids=lambda c: str(c["id"]),
    )
    def test_step_up_amount_threshold_bva(self, case: dict[str, object]) -> None:
        threshold = Decimal(str(_STEP_UP_DATASET["threshold"]))
        amount = Decimal(str(case["amount"]))
        assert OperationPolicy.requires_step_up(amount, threshold) is bool(case["expected_step_up"])

    @allure.id("TC-AUTH-023")
    @pytest.mark.parametrize(
        "case",
        _STEP_UP_DATASET["crypto_cases"],
        ids=lambda c: str(c["id"]),
    )
    def test_crypto_step_up_threshold_bva(self, case: dict[str, object]) -> None:
        currency = str(case["currency"])
        amount = Decimal(str(case["amount"]))
        assert (
            OperationPolicy.requires_step_up_for(
                transfer_rail="CRYPTO",
                currency=currency,
                amount=amount,
                bank_threshold=Decimal("50000.00"),
            )
            is bool(case["expected_step_up"])
        )

    @allure.id("TC-AUTH-019")
    def test_bola_operation_visibility(self) -> None:
        owner = uuid.uuid4()
        stranger = uuid.uuid4()
        assert (
            OperationPolicy.can_view_operation(
                role=RoleCode.CLIENT, actor_user_id=owner, owner_user_id=owner
            )
            is True
        )
        assert (
            OperationPolicy.can_view_operation(
                role=RoleCode.CLIENT, actor_user_id=stranger, owner_user_id=owner
            )
            is False
        )
        assert (
            OperationPolicy.can_view_operation(
                role=RoleCode.COMPLIANCE, actor_user_id=stranger, owner_user_id=owner
            )
            is True
        )

    @allure.id("TC-AUTH-021")
    def test_sanitizer_redacts_nested_secrets(self) -> None:
        raw = {
            "email": "user@fingate.local",
            "password": "SecretPassword1!",
            "jwt_secret_key": "xyz",
            "nested": {
                "refresh_token": "abc",
                "totp_secret": "XYZ",
                "items": [{"cvv": "999", "snils": "123-456", "safe": "ok"}],
            },
        }
        cleaned = sanitize_dict(raw)
        assert cleaned["email"] == "user@fingate.local"
        assert cleaned["password"] == REDACTED_VALUE
        assert cleaned["jwt_secret_key"] == REDACTED_VALUE
        assert cleaned["nested"] == {
            "refresh_token": REDACTED_VALUE,
            "totp_secret": REDACTED_VALUE,
            "items": [{"cvv": REDACTED_VALUE, "snils": REDACTED_VALUE, "safe": "ok"}],
        }

    @allure.id("TC-AUTH-022")
    def test_settings_enforces_prod_cookie_secure_and_no_wildcard_cors(self) -> None:
        with pytest.raises(ValueError, match="COOKIE_SECURE"):
            Settings(
                APP_ENV="production",
                DATABASE_URL="postgresql+asyncpg://u:p@127.0.0.1:5432/db",
                JWT_SECRET_KEY="a1b2c3d4e5f6g7h8i9j0k1l2m3n4o5p6",
                COOKIE_SECURE=False,
            )
        with pytest.raises(ValueError, match="Wildcard"):
            Settings(
                APP_ENV="development",
                DATABASE_URL="postgresql+asyncpg://u:p@127.0.0.1:5432/db",
                JWT_SECRET_KEY="a1b2c3d4e5f6g7h8i9j0k1l2m3n4o5p6",
                CORS_ALLOWED_ORIGINS="*",
            )
