from __future__ import annotations

import asyncio
import os
import pathlib
import secrets
import sys
from decimal import Decimal

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import select  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.db.models import FintechOperationModel, RoleModel, UserModel  # noqa: E402
from app.db.seed import seed_rbac_and_demo_users  # noqa: E402
from app.db.session import create_engine_and_sessionmaker  # noqa: E402
from app.modules.auth.crypto import PasswordHasher  # noqa: E402
from app.modules.rbac.constants import AccountStatus, RoleCode  # noqa: E402
from app.ports.clock import SystemClock  # noqa: E402


async def run_seed() -> None:
    settings = get_settings()
    demo_pw = os.environ.get("FINGATE_DEMO_PASSWORD") or f"Fg!{secrets.token_urlsafe(10)}9a"
    hasher = PasswordHasher()
    clock = SystemClock()
    now = clock.now()

    engine, factory = create_engine_and_sessionmaker(settings.DATABASE_URL)
    try:
        async with factory() as session:
            await seed_rbac_and_demo_users(session)
            roles = {
                r.code: r.id
                for r in (await session.execute(select(RoleModel))).scalars().all()
            }
            accounts = [
                ("client@fingate.ru", "Соколов Артём (Клиент)", RoleCode.CLIENT.value),
                ("operator@fingate.ru", "Смирнова Анна (Оператор)", RoleCode.OPERATOR.value),
                ("compliance@fingate.ru", "Волков Дмитрий (Комплаенс)", RoleCode.COMPLIANCE.value),
                ("admin@fingate.ru", "Орлов Павел (Администратор)", RoleCode.ADMIN.value),
            ]
            created_emails: list[tuple[str, str]] = []
            client_user: UserModel | None = None
            for email, full_name, role_code in accounts:
                user = await session.scalar(select(UserModel).where(UserModel.email == email))
                if user is None:
                    user = UserModel(
                        email=email,
                        full_name=full_name,
                        password_hash=hasher.hash(demo_pw),
                        role_id=roles[role_code],
                        status=AccountStatus.ACTIVE.value,
                        pdn_consent_at=now,
                    )
                    session.add(user)
                    await session.flush()
                    created_emails.append((email, role_code))
                if role_code == RoleCode.CLIENT.value:
                    client_user = user

            if client_user is not None:
                existing_ops = (
                    await session.execute(
                        select(FintechOperationModel).where(
                            FintechOperationModel.owner_user_id == client_user.id
                        )
                    )
                ).scalars().all()
                if not existing_ops:
                    session.add_all(
                        [
                            FintechOperationModel(
                                owner_user_id=client_user.id,
                                recipient_account="40817810000000001001",
                                amount=Decimal("12500.00"),
                                currency="RUB",
                                description="Оплата услуг связи",
                                status="PENDING",
                                requires_step_up=False,
                            ),
                            FintechOperationModel(
                                owner_user_id=client_user.id,
                                recipient_account="40817810000000009009",
                                amount=Decimal("85000.00"),
                                currency="RUB",
                                description="Крупный контрактный платёж",
                                status="REVIEW",
                                requires_step_up=True,
                                step_up_verified_at=now,
                            ),
                        ]
                    )
            await session.commit()

        if created_emails:
            print("Demo accounts seeded:")
            for email, role_code in created_emails:
                print(f"  - {role_code}: {email}")
            if not os.environ.get("FINGATE_DEMO_PASSWORD"):
                print(f"Generated local dev demo password: {demo_pw}")
        else:
            print("Demo accounts already present.")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(run_seed())
