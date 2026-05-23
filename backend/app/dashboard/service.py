from collections import defaultdict
from datetime import timedelta

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import func, select

from app.apps.models import App
from app.core.time import now_in_app_timezone, today_bounds
from app.dashboard.schemas import DashboardDailyStat, DashboardStats
from app.executions.models import ClientExecution
from app.terminals.models import TerminalToken
from app.ws.router import manager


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

    active_tokens_r = await session.execute(
        select(func.count()).select_from(TerminalToken).where(
            TerminalToken.is_active == True,
        )
    )
    active_tokens = active_tokens_r.scalar_one() or 0

    inactive_tokens_r = await session.execute(
        select(func.count()).select_from(TerminalToken).where(
            TerminalToken.is_active == False,
        )
    )
    inactive_tokens = inactive_tokens_r.scalar_one() or 0

    bound_tokens_r = await session.execute(
        select(func.count()).select_from(TerminalToken).where(
            TerminalToken.bind_machine.is_not(None),
        )
    )
    bound_tokens = bound_tokens_r.scalar_one() or 0

    trend_start = now_in_app_timezone().replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
    ) - timedelta(days=6)
    trend_rows_r = await session.execute(
        select(ClientExecution.created_at, ClientExecution.status).where(
            ClientExecution.created_at >= trend_start,
        )
    )
    trend_map: dict[str, dict[str, int]] = defaultdict(
        lambda: {"executions": 0, "success": 0, "failed": 0},
    )
    for created_at, status in trend_rows_r.all():
        if created_at is None:
            continue
        day_key = created_at.astimezone(trend_start.tzinfo).date().isoformat()
        trend_map[day_key]["executions"] += 1
        if status == "success":
            trend_map[day_key]["success"] += 1
        elif status == "failed":
            trend_map[day_key]["failed"] += 1

    daily_stats: list[DashboardDailyStat] = []
    for offset in range(7):
        current_date = (trend_start + timedelta(days=offset)).date().isoformat()
        day_stats = trend_map[current_date]
        daily_stats.append(
            DashboardDailyStat(
                date=current_date,
                executions=day_stats["executions"],
                success=day_stats["success"],
                failed=day_stats["failed"],
            )
        )

    return DashboardStats(
        apps_count=apps_count,
        today_pending=today_running,
        today_executions=today_total,
        today_success=today_success,
        today_failed=today_failed,
        platforms_count=0,
        shops_count=0,
        online_terminals=len(manager.client_info),
        active_tokens=active_tokens,
        inactive_tokens=inactive_tokens,
        bound_tokens=bound_tokens,
        daily_stats=daily_stats,
    )
