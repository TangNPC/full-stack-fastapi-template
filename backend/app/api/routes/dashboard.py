from datetime import datetime, timezone, date
from fastapi import APIRouter
from sqlmodel import select, func

from app.api.deps import SessionDep
from app.models import (
    App, TaskExecution, Platform, Shop, DashboardStats,
)

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardStats)
def get_dashboard(session: SessionDep):
    apps_count = session.exec(select(func.count()).select_from(App)).one() or 0
    platforms_count = session.exec(select(func.count()).select_from(Platform)).one() or 0
    shops_count = session.exec(select(func.count()).select_from(Shop)).one() or 0

    today = date.today()
    today_start = datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc)
    today_end = datetime.combine(today, datetime.max.time(), tzinfo=timezone.utc)

    today_total = session.exec(
        select(func.count()).select_from(TaskExecution).where(
            TaskExecution.created_at >= today_start,
            TaskExecution.created_at <= today_end,
        )
    ).one() or 0

    today_success = session.exec(
        select(func.count()).select_from(TaskExecution).where(
            TaskExecution.created_at >= today_start,
            TaskExecution.created_at <= today_end,
            TaskExecution.status == "success",
        )
    ).one() or 0

    today_failed = session.exec(
        select(func.count()).select_from(TaskExecution).where(
            TaskExecution.created_at >= today_start,
            TaskExecution.created_at <= today_end,
            TaskExecution.status == "failed",
        )
    ).one() or 0

    today_pending = session.exec(
        select(func.count()).select_from(TaskExecution).where(
            TaskExecution.created_at >= today_start,
            TaskExecution.created_at <= today_end,
            TaskExecution.status == "pending",
        )
    ).one() or 0

    return DashboardStats(
        apps_count=apps_count,
        today_pending=today_pending,
        today_executions=today_total,
        today_success=today_success,
        today_failed=today_failed,
        platforms_count=platforms_count,
        shops_count=shops_count,
    )
