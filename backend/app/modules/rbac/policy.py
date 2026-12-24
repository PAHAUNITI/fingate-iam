from __future__ import annotations

import uuid
from decimal import Decimal

from app.modules.rbac.constants import (
    ROLE_PERMISSIONS_MATRIX,
    AccountStatus,
    PermissionCode,
    RoleCode,
)

BANK_CURRENCIES: frozenset[str] = frozenset({"RUB", "USD", "EUR"})
CRYPTO_CURRENCIES: frozenset[str] = frozenset({"USDT", "BTC", "ETH"})
CRYPTO_STEP_UP_THRESHOLDS: dict[str, Decimal] = {
    "USDT": Decimal("500.00"),
    "ETH": Decimal("0.25"),
    "BTC": Decimal("0.01"),
}


class RbacPolicy:
    """Domain-level RBAC and account status authorization checks."""

    @staticmethod
    def has_permission(role: RoleCode, permission: PermissionCode) -> bool:
        return permission in ROLE_PERMISSIONS_MATRIX.get(role, frozenset())

    @staticmethod
    def is_account_active(status: AccountStatus) -> bool:
        return status == AccountStatus.ACTIVE

    @staticmethod
    def permissions_for(role: RoleCode) -> list[str]:
        return sorted(perm.value for perm in ROLE_PERMISSIONS_MATRIX.get(role, frozenset()))


class OperationPolicy:
    """Domain policy for operations: Step-Up threshold, BOLA ownership, and review rights."""

    @staticmethod
    def step_up_threshold_for(
        *, transfer_rail: str, currency: str, bank_threshold: Decimal
    ) -> Decimal:
        """Return Step-Up threshold for the selected rail and asset."""
        if transfer_rail == "CRYPTO":
            return CRYPTO_STEP_UP_THRESHOLDS.get(currency, Decimal("500.00"))
        return bank_threshold

    @staticmethod
    def requires_step_up(amount: Decimal, threshold: Decimal) -> bool:
        return amount >= threshold

    @classmethod
    def requires_step_up_for(
        cls,
        *,
        transfer_rail: str,
        currency: str,
        amount: Decimal,
        bank_threshold: Decimal,
    ) -> bool:
        threshold = cls.step_up_threshold_for(
            transfer_rail=transfer_rail,
            currency=currency,
            bank_threshold=bank_threshold,
        )
        return cls.requires_step_up(amount, threshold)

    @staticmethod
    def can_view_operation(
        *, role: RoleCode, actor_user_id: uuid.UUID, owner_user_id: uuid.UUID
    ) -> bool:
        if RbacPolicy.has_permission(role, PermissionCode.OPERATIONS_READ_ALL):
            return True
        return actor_user_id == owner_user_id

    @staticmethod
    def can_review_operation(*, role: RoleCode, operation_status: str) -> bool:
        if operation_status == "PENDING":
            return RbacPolicy.has_permission(role, PermissionCode.OPERATIONS_REVIEW_STANDARD)
        if operation_status == "REVIEW":
            return RbacPolicy.has_permission(role, PermissionCode.OPERATIONS_REVIEW_FLAGGED)
        return False
