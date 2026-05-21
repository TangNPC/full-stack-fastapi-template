from sqlmodel import SQLModel


class DashboardStats(SQLModel):
    apps_count: int = 0
    today_pending: int = 0
    today_executions: int = 0
    today_success: int = 0
    today_failed: int = 0
    platforms_count: int = 0
    shops_count: int = 0
