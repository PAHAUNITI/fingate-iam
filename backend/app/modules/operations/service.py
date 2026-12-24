from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import ForbiddenError, NotFoundError
from app.db.models import FintechOperationModel
from app.modules.audit.service import AuditEventInput, AuditService
from app.modules.auth.crypto import PasswordHasher
from app.modules.auth.mfa import MfaService
from app.modules.auth.step_up import verify_step_up_credentials
from app.modules.operations.schemas import (
    CreateOperationRequest,
    OperationResponse,
    ReviewOperationRequest,
)
from app.modules.rbac.constants import PermissionCode
from app.modules.rbac.dependencies import AuthenticatedActor, RequestContext
from app.modules.rbac.policy import OperationPolicy, RbacPolicy
from app.ports.clock import ClockProvider


class OperationsService:
    """FinTech operations domain service enforcing BOLA, Step-Up threshold, and RBAC review."""

    def __init__(self, settings: Settings, clock: ClockProvider) -> None:
        self._settings = settings
        self._clock = clock
        self._hasher = PasswordHasher()
        self._mfa = MfaService()

    async def create_operation(
        self,
        db: AsyncSession,
        actor: AuthenticatedActor,
        payload: CreateOperationRequest,
        ctx: RequestContext,
    ) -> OperationResponse:
        now = self._clock.now()
        needs_step_up = OperationPolicy.requires_step_up_for(
            transfer_rail=payload.transfer_rail,
            currency=payload.currency,
            amount=payload.amount,
            bank_threshold=self._settings.STEP_UP_AMOUNT_THRESHOLD,
        )
        step_up_at = None
        op_status = "PENDING"
        if needs_step_up:
            await verify_step_up_credentials(
                db=db,
                user=actor.user,
                password=payload.step_up_password,
                totp_code=payload.step_up_totp_code,
                hasher=self._hasher,
                mfa_service=self._mfa,
                ctx=ctx,
            )
            step_up_at = now
            op_status = "REVIEW"

        op = await self._persist_operation(
            db,
            actor=actor,
            payload=payload,
            op_status=op_status,
            needs_step_up=needs_step_up,
            step_up_at=step_up_at,
            ctx=ctx,
        )
        return OperationResponse.model_validate(op)

    async def list_operations(
        self, db: AsyncSession, actor: AuthenticatedActor, *, limit: int = 100, offset: int = 0
    ) -> list[OperationResponse]:
        can_read_all = RbacPolicy.has_permission(actor.role, PermissionCode.OPERATIONS_READ_ALL)
        can_read_own = RbacPolicy.has_permission(actor.role, PermissionCode.OPERATIONS_READ_OWN)
        if not can_read_all and not can_read_own:
            raise ForbiddenError("Operation listing forbidden for current role", code="FORBIDDEN")

        stmt = (
            select(FintechOperationModel)
            .order_by(FintechOperationModel.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        if not can_read_all:
            stmt = stmt.where(FintechOperationModel.owner_user_id == actor.user.id)
        rows = (await db.execute(stmt)).scalars().all()
        return [OperationResponse.model_validate(row) for row in rows]

    async def get_operation(
        self, db: AsyncSession, actor: AuthenticatedActor, operation_id: uuid.UUID
    ) -> OperationResponse:
        can_read_all = RbacPolicy.has_permission(actor.role, PermissionCode.OPERATIONS_READ_ALL)
        can_read_own = RbacPolicy.has_permission(actor.role, PermissionCode.OPERATIONS_READ_OWN)
        if not can_read_all and not can_read_own:
            raise ForbiddenError("Operation access forbidden for current role", code="FORBIDDEN")

        op = await db.scalar(
            select(FintechOperationModel).where(FintechOperationModel.id == operation_id)
        )
        if op is None or not OperationPolicy.can_view_operation(
            role=actor.role, actor_user_id=actor.user.id, owner_user_id=op.owner_user_id
        ):
            raise NotFoundError("Operation not found", code="OPERATION_NOT_FOUND")
        return OperationResponse.model_validate(op)

    async def review_operation(
        self,
        db: AsyncSession,
        actor: AuthenticatedActor,
        operation_id: uuid.UUID,
        payload: ReviewOperationRequest,
        ctx: RequestContext,
    ) -> OperationResponse:
        can_review_std = RbacPolicy.has_permission(
            actor.role, PermissionCode.OPERATIONS_REVIEW_STANDARD
        )
        can_review_aml = RbacPolicy.has_permission(
            actor.role, PermissionCode.OPERATIONS_REVIEW_FLAGGED
        )
        if not can_review_std and not can_review_aml:
            raise ForbiddenError(
                "Operation review is not permitted for role", code="REVIEW_FORBIDDEN"
            )

        op = await db.scalar(
            select(FintechOperationModel)
            .where(FintechOperationModel.id == operation_id)
            .with_for_update()
        )
        if op is None:
            raise NotFoundError("Operation not found", code="OPERATION_NOT_FOUND")
        if op.owner_user_id == actor.user.id:
            raise ForbiddenError(
                "Self-review of own operation is forbidden", code="REVIEW_FORBIDDEN"
            )
        if not OperationPolicy.can_review_operation(role=actor.role, operation_status=op.status):
            raise ForbiddenError(
                "Operation cannot be reviewed by current role", code="REVIEW_FORBIDDEN"
            )

        op.status = payload.decision
        op.reviewed_by_id = actor.user.id
        op.review_note = payload.review_note
        await AuditService.record(
            db,
            AuditEventInput(
                actor_user_id=actor.user.id,
                event_type="OPERATION_REVIEWED",
                outcome="SUCCESS",
                ip_address=ctx.ip_address,
                user_agent=ctx.user_agent,
                request_id=ctx.request_id,
                details={"operation_id": str(op.id), "decision": payload.decision},
            ),
        )
        await db.commit()
        await db.refresh(op)
        return OperationResponse.model_validate(op)

    async def _persist_operation(
        self,
        db: AsyncSession,
        *,
        actor: AuthenticatedActor,
        payload: CreateOperationRequest,
        op_status: str,
        needs_step_up: bool,
        step_up_at: object,
        ctx: RequestContext,
    ) -> FintechOperationModel:
        op = FintechOperationModel(
            owner_user_id=actor.user.id,
            transfer_rail=payload.transfer_rail,
            recipient_account=payload.recipient_account,
            amount=payload.amount,
            currency=payload.currency,
            description=payload.description,
            status=op_status,
            requires_step_up=needs_step_up,
            step_up_verified_at=step_up_at,
        )
        db.add(op)
        await db.flush()
        await AuditService.record(
            db,
            AuditEventInput(
                actor_user_id=actor.user.id,
                event_type="OPERATION_CREATED",
                outcome="SUCCESS",
                ip_address=ctx.ip_address,
                user_agent=ctx.user_agent,
                request_id=ctx.request_id,
                details={
                    "operation_id": str(op.id),
                    "transfer_rail": payload.transfer_rail,
                    "currency": payload.currency,
                    "amount": str(payload.amount),
                    "status": op_status,
                    "requires_step_up": needs_step_up,
                },
            ),
        )
        await db.commit()
        await db.refresh(op)
        return op
