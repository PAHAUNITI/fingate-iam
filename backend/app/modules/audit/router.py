from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AuditLogModel
from app.modules.audit.schemas import AuditLogResponse
from app.modules.rbac.constants import PermissionCode
from app.modules.rbac.dependencies import AuthenticatedActor, get_db, require_permission

router = APIRouter(prefix="/api/audit-logs", tags=["audit"])


@router.get("", response_model=list[AuditLogResponse])
async def list_audit_logs(
    event_type: str | None = Query(default=None, max_length=64),
    outcome: str | None = Query(default=None, max_length=16),
    limit: int = Query(default=100, ge=1, le=200),
    _actor: AuthenticatedActor = Depends(require_permission(PermissionCode.AUDIT_READ)),
    db: AsyncSession = Depends(get_db),
) -> list[AuditLogResponse]:
    stmt = select(AuditLogModel).order_by(AuditLogModel.id.desc()).limit(limit)
    if event_type:
        stmt = stmt.where(AuditLogModel.event_type == event_type)
    if outcome:
        stmt = stmt.where(AuditLogModel.outcome == outcome)
    rows = (await db.execute(stmt)).scalars().all()
    return [AuditLogResponse.model_validate(row) for row in rows]
