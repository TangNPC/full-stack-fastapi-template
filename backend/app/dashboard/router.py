from fastapi import APIRouter

from app.api.deps import AsyncSessionDep
from app.dashboard import service
from app.dashboard.schemas import DashboardStats

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardStats)
async def get_dashboard(session: AsyncSessionDep):
    return await service.get_dashboard(session)
