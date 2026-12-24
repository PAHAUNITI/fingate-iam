"""Add BANK and CRYPTO transfer rails to fintech_operations.

Revision ID: 0002_transfer_rails
Revises: 0001_initial
Create Date: 2026-12-24
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002_transfer_rails"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "fintech_operations",
        sa.Column("transfer_rail", sa.String(length=16), server_default="BANK", nullable=False),
    )
    op.alter_column(
        "fintech_operations",
        "recipient_account",
        type_=sa.String(length=96),
        existing_type=sa.String(length=64),
        existing_nullable=False,
    )
    op.alter_column(
        "fintech_operations",
        "currency",
        type_=sa.String(length=8),
        existing_type=sa.String(length=3),
        existing_nullable=False,
    )
    op.alter_column(
        "fintech_operations",
        "amount",
        type_=sa.Numeric(precision=18, scale=6),
        existing_type=sa.Numeric(precision=14, scale=2),
        existing_nullable=False,
    )
    op.drop_constraint("ck_fintech_ops_currency", "fintech_operations", type_="check")
    op.create_check_constraint(
        "ck_fintech_ops_rail",
        "fintech_operations",
        "transfer_rail IN ('BANK', 'CRYPTO')",
    )
    op.create_check_constraint(
        "ck_fintech_ops_currency",
        "fintech_operations",
        "currency IN ('RUB', 'USD', 'EUR', 'USDT', 'BTC', 'ETH')",
    )
    op.create_check_constraint(
        "ck_fintech_ops_rail_currency",
        "fintech_operations",
        "(transfer_rail = 'BANK' AND currency IN ('RUB', 'USD', 'EUR')) OR "
        "(transfer_rail = 'CRYPTO' AND currency IN ('USDT', 'BTC', 'ETH'))",
    )


def downgrade() -> None:
    op.drop_constraint("ck_fintech_ops_rail_currency", "fintech_operations", type_="check")
    op.drop_constraint("ck_fintech_ops_currency", "fintech_operations", type_="check")
    op.drop_constraint("ck_fintech_ops_rail", "fintech_operations", type_="check")
    op.create_check_constraint(
        "ck_fintech_ops_currency",
        "fintech_operations",
        "currency IN ('RUB', 'USD', 'EUR')",
    )
    op.alter_column(
        "fintech_operations",
        "amount",
        type_=sa.Numeric(precision=14, scale=2),
        existing_type=sa.Numeric(precision=18, scale=6),
        existing_nullable=False,
    )
    op.alter_column(
        "fintech_operations",
        "currency",
        type_=sa.String(length=3),
        existing_type=sa.String(length=8),
        existing_nullable=False,
    )
    op.alter_column(
        "fintech_operations",
        "recipient_account",
        type_=sa.String(length=64),
        existing_type=sa.String(length=96),
        existing_nullable=False,
    )
    op.drop_column("fintech_operations", "transfer_rail")
