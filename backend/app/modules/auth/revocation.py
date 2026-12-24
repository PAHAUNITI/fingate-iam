from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import RevokedAccessTokenModel


async def blacklist_access_jti(
    db: AsyncSession, user_id: uuid.UUID, jti: uuid.UUID, expires_at: datetime
) -> None:
    """Atomically persist access token JTI into PostgreSQL revocation blacklist."""
    stmt = (
        pg_insert(RevokedAccessTokenModel)
        .values(jti=jti, user_id=user_id, expires_at=expires_at.astimezone(UTC))
        .on_conflict_do_nothing(index_elements=["jti"])
    )
    await db.execute(stmt)
