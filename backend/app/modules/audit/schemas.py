from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_user_id: uuid.UUID | None
    event_type: str
    outcome: str
    ip_address: str
    user_agent: str
    request_id: str
    details: dict[str, object]
    created_at: datetime
