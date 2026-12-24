from __future__ import annotations

import re
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_serializer, model_validator

from app.modules.rbac.policy import BANK_CURRENCIES, CRYPTO_CURRENCIES

_BANK_ACCOUNT_RE = re.compile(r"^[A-Z0-9]{10,32}$")
_CRYPTO_ADDRESS_PATTERNS: dict[str, re.Pattern[str]] = {
    "ETH": re.compile(r"^0x[0-9a-fA-F]{40}$"),
    "USDT": re.compile(r"^(0x[0-9a-fA-F]{40}|T[1-9A-HJ-NP-Za-km-z]{33})$"),
    "BTC": re.compile(r"^(bc1[ac-hj-np-z02-9]{25,59}|[13][1-9A-HJ-NP-Za-km-z]{25,34})$"),
}


class StrictInputModel(BaseModel):
    """Base strict DTO rejecting unknown fields and trimming strings."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class CreateOperationRequest(StrictInputModel):
    """Bank or crypto transfer creation request with strict rail and recipient validation."""

    transfer_rail: Literal["BANK", "CRYPTO"] = "BANK"
    recipient_account: str = Field(min_length=10, max_length=96)
    amount: Decimal = Field(gt=Decimal("0"), max_digits=18, decimal_places=6)
    currency: Literal["RUB", "USD", "EUR", "USDT", "BTC", "ETH"] = "RUB"
    description: str = Field(default="", max_length=200)
    step_up_password: str | None = Field(default=None, min_length=1, max_length=128)
    step_up_totp_code: str | None = Field(default=None, min_length=6, max_length=6)

    @model_validator(mode="after")
    def validate_rail_and_recipient(self) -> CreateOperationRequest:
        if self.transfer_rail == "BANK":
            if self.currency not in BANK_CURRENCIES:
                raise ValueError("Банковский перевод поддерживает только RUB, USD или EUR")
            normalized = self.recipient_account.upper()
            if not _BANK_ACCOUNT_RE.match(normalized):
                raise ValueError(
                    "Некорректный формат банковского счёта/IBAN (10–32 символов A-Z0-9)"
                )
            self.recipient_account = normalized
            exp = self.amount.as_tuple().exponent
            if isinstance(exp, int) and exp < -2:
                raise ValueError("Банковская сумма поддерживает не более 2 знаков после запятой")
            return self

        if self.currency not in CRYPTO_CURRENCIES:
            raise ValueError("Криптоперевод поддерживает только USDT, BTC или ETH")
        wallet_re = _CRYPTO_ADDRESS_PATTERNS[self.currency]
        if not wallet_re.match(self.recipient_account):
            raise ValueError(f"Некорректный адрес кошелька для сети {self.currency}")
        return self


class ReviewOperationRequest(StrictInputModel):
    """Operator or Compliance review decision input."""

    decision: Literal["APPROVED", "REJECTED"]
    review_note: str = Field(default="", max_length=255)


def _format_amount_for_response(value: Decimal, transfer_rail: str) -> str:
    if transfer_rail == "BANK":
        return str(value.quantize(Decimal("0.01")))
    normalized = value.normalize()
    text = format(normalized, "f")
    if "." not in text:
        return f"{text}.00"
    integer, frac = text.split(".", 1)
    if len(frac) == 1:
        return f"{integer}.{frac}0"
    return text


class OperationResponse(BaseModel):
    """Serialized bank or crypto transfer record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    owner_user_id: uuid.UUID
    transfer_rail: str
    recipient_account: str
    amount: Decimal
    currency: str
    description: str
    status: str
    requires_step_up: bool
    step_up_verified_at: datetime | None
    reviewed_by_id: uuid.UUID | None
    review_note: str | None
    created_at: datetime

    @field_serializer("amount")
    def serialize_amount(self, value: Decimal) -> str:
        return _format_amount_for_response(value, self.transfer_rail)
