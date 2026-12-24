from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.config import Settings
from app.modules.qa.schemas import (
    EvaluatePolicyRequest,
    EvaluatePolicyResponse,
    QaOverviewResponse,
)
from app.modules.qa.service import QaWorkbenchService
from app.modules.rbac.dependencies import AuthenticatedActor, get_app_settings, get_current_actor

router = APIRouter(prefix="/api/qa", tags=["qa"])


def _qa_service() -> QaWorkbenchService:
    return QaWorkbenchService()


@router.get("/overview", response_model=QaOverviewResponse)
async def get_qa_overview(
    _actor: AuthenticatedActor = Depends(get_current_actor),
    settings: Settings = Depends(get_app_settings),
    service: QaWorkbenchService = Depends(_qa_service),
) -> QaOverviewResponse:
    return service.build_overview(settings)


@router.post("/evaluate", response_model=EvaluatePolicyResponse)
async def evaluate_qa_policy(
    payload: EvaluatePolicyRequest,
    _actor: AuthenticatedActor = Depends(get_current_actor),
    settings: Settings = Depends(get_app_settings),
    service: QaWorkbenchService = Depends(_qa_service),
) -> EvaluatePolicyResponse:
    return service.evaluate_policy(payload, settings)
