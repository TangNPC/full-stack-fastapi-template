from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import AsyncSessionDep, CurrentUserAsync, has_permission
from app.dashboard import service
from app.dashboard.schemas import DashboardStats

router = APIRouter(prefix="/dashboard", tags=["dashboard"])
DashboardPermission = Annotated[object, Depends(has_permission("dashboard"))]


@router.get("", response_model=DashboardStats)
async def get_dashboard(
    session: AsyncSessionDep,
    _: DashboardPermission,
    current_user: CurrentUserAsync,
):
    return await service.get_dashboard(session)
