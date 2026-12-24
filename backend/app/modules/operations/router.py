from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.operations.schemas import (
    CreateOperationRequest,
    OperationResponse,
    ReviewOperationRequest,
)
from app.modules.operations.service import OperationsService
from app.modules.rbac.constants import PermissionCode
from app.modules.rbac.dependencies import (
    AuthenticatedActor,
    RequestContext,
    get_app_settings,
    get_clock,
    get_current_actor,
    get_db,
    get_request_context,
    require_permission,
)
from app.ports.clock import ClockProvider

router = APIRouter(prefix="/api/operations", tags=["operations"])


def _ops_service(
    settings: Settings = Depends(get_app_settings),
    clock: ClockProvider = Depends(get_clock),
) -> OperationsService:
    return OperationsService(settings=settings, clock=clock)


@router.post("", response_model=OperationResponse, status_code=status.HTTP_201_CREATED)
async def create_operation(
    payload: CreateOperationRequest,
    actor: AuthenticatedActor = Depends(require_permission(PermissionCode.OPERATIONS_CREATE)),
    db: AsyncSession = Depends(get_db),
    ctx: RequestContext = Depends(get_request_context),
    service: OperationsService = Depends(_ops_service),
) -> OperationResponse:
    return await service.create_operation(db, actor, payload, ctx)


@router.get("", response_model=list[OperationResponse])
async def list_operations(
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
    service: OperationsService = Depends(_ops_service),
) -> list[OperationResponse]:
    return await service.list_operations(db, actor, limit=limit, offset=offset)


@router.get("/{operation_id}", response_model=OperationResponse)
async def get_operation(
    operation_id: uuid.UUID,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
    service: OperationsService = Depends(_ops_service),
) -> OperationResponse:
    return await service.get_operation(db, actor, operation_id)


@router.post("/{operation_id}/review", response_model=OperationResponse)
async def review_operation(
    operation_id: uuid.UUID,
    payload: ReviewOperationRequest,
    actor: AuthenticatedActor = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
    ctx: RequestContext = Depends(get_request_context),
    service: OperationsService = Depends(_ops_service),
) -> OperationResponse:
    return await service.review_operation(db, actor, operation_id, payload, ctx)
