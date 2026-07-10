from collections import defaultdict
from datetime import timedelta

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import func, select

from app.auth.models import User
from app.core.time import now_in_app_timezone, today_bounds
from app.dashboard.schemas import DashboardDailyStat, DashboardStats
from app.login_records.models import LoginRecord
from app.roles.models import Role
from app.system_settings.models import SystemSetting


async def get_dashboard(session: AsyncSession) -> DashboardStats:
    users_r = await session.execute(select(func.count()).select_from(User))
    users_count = users_r.scalar_one() or 0

    roles_r = await session.execute(select(func.count()).select_from(Role))
    roles_count = roles_r.scalar_one() or 0

    login_records_r = await session.execute(
        select(func.count()).select_from(LoginRecord)
    )
    login_records_count = login_records_r.scalar_one() or 0

    settings_r = await session.execute(
        select(func.count()).select_from(SystemSetting)
    )
    system_settings_count = settings_r.scalar_one() or 0

    active_users_r = await session.execute(
        select(func.count()).select_from(User).where(User.is_active == True)
    )
    active_users = active_users_r.scalar_one() or 0

    today_start, today_end = today_bounds()

    today_logins_r = await session.execute(
        select(func.count()).select_from(LoginRecord).where(
            LoginRecord.logged_in_at >= today_start,
            LoginRecord.logged_in_at <= today_end,
        )
    )
    today_logins = today_logins_r.scalar_one() or 0

    trend_start = now_in_app_timezone().replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
    ) - timedelta(days=6)
    trend_rows_r = await session.execute(
        select(LoginRecord.logged_in_at).where(
            LoginRecord.logged_in_at >= trend_start,
        )
    )
    trend_map: dict[str, int] = defaultdict(int)
    for (logged_in_at,) in trend_rows_r.all():
        if logged_in_at is None:
            continue
        day_key = logged_in_at.astimezone(trend_start.tzinfo).date().isoformat()
        trend_map[day_key] += 1

    daily_stats: list[DashboardDailyStat] = []
    for offset in range(7):
        current_date = (trend_start + timedelta(days=offset)).date().isoformat()
        daily_stats.append(
            DashboardDailyStat(
                date=current_date,
                logins=trend_map[current_date],
            )
        )

    return DashboardStats(
        users_count=users_count,
        roles_count=roles_count,
        login_records_count=login_records_count,
        system_settings_count=system_settings_count,
        today_logins=today_logins,
        active_users=active_users,
        daily_stats=daily_stats,
    )
