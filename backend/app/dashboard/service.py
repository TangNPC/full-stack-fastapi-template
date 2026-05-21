from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import func, select

from app.apps.models import App
from app.core.time import today_bounds
from app.dashboard.schemas import DashboardStats
from app.executions.models import ClientExecution


async def get_dashboard(session: AsyncSession) -> DashboardStats:
    apps_r = await session.execute(select(func.count()).select_from(App))
    apps_count = apps_r.scalar_one() or 0

    today_start, today_end = today_bounds()

    today_total_r = await session.execute(
        select(func.count()).select_from(ClientExecution).where(
            ClientExecution.created_at >= today_start,
            ClientExecution.created_at <= today_end,
        )
    )
    today_total = today_total_r.scalar_one() or 0

    today_success_r = await session.execute(
        select(func.count()).select_from(ClientExecution).where(
            ClientExecution.created_at >= today_start,
            ClientExecution.created_at <= today_end,
            ClientExecution.status == "success",
        )
    )
    today_success = today_success_r.scalar_one() or 0

    today_failed_r = await session.execute(
        select(func.count()).select_from(ClientExecution).where(
            ClientExecution.created_at >= today_start,
            ClientExecution.created_at <= today_end,
            ClientExecution.status == "failed",
        )
    )
    today_failed = today_failed_r.scalar_one() or 0

    today_running_r = await session.execute(
        select(func.count()).select_from(ClientExecution).where(
            ClientExecution.created_at >= today_start,
            ClientExecution.created_at <= today_end,
            ClientExecution.status == "running",
        )
    )
    today_running = today_running_r.scalar_one() or 0

    return DashboardStats(
        apps_count=apps_count,
        today_pending=today_running,
        today_executions=today_total,
        today_success=today_success,
        today_failed=today_failed,
        platforms_count=0,
        shops_count=0,
    )
