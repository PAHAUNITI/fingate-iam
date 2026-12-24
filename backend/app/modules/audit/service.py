from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.sanitizer import sanitize_dict
from app.db.models import AuditLogModel


@dataclass(frozen=True, slots=True)
class AuditEventInput:
    event_type: str
    outcome: str
    ip_address: str
    user_agent: str
    request_id: str
    actor_user_id: uuid.UUID | None = None
    details: dict[str, object] = field(default_factory=dict)


class AuditService:
    """Append-only audit log writer with recursive secret redaction."""

    @staticmethod
    async def record(session: AsyncSession, event: AuditEventInput) -> None:
        entry = AuditLogModel(
            actor_user_id=event.actor_user_id,
            event_type=event.event_type,
            outcome=event.outcome,
            ip_address=event.ip_address[:45],
            user_agent=event.user_agent[:255],
            request_id=event.request_id[:64],
            details=sanitize_dict(event.details),
        )
        session.add(entry)
        await session.flush()
