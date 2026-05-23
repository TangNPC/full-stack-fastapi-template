from sqlmodel import SQLModel


class DashboardDailyStat(SQLModel):
    date: str
    executions: int = 0
    success: int = 0
    failed: int = 0


class DashboardStats(SQLModel):
    apps_count: int = 0
    today_pending: int = 0
    today_executions: int = 0
    today_success: int = 0
    today_failed: int = 0
    platforms_count: int = 0
    shops_count: int = 0
    online_terminals: int = 0
    active_tokens: int = 0
    inactive_tokens: int = 0
    bound_tokens: int = 0
    daily_stats: list[DashboardDailyStat] = []
