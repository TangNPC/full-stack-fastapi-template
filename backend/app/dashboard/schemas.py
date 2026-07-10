from sqlmodel import SQLModel


class DashboardDailyStat(SQLModel):
    date: str
    logins: int = 0


class DashboardStats(SQLModel):
    users_count: int = 0
    roles_count: int = 0
    login_records_count: int = 0
    system_settings_count: int = 0
    today_logins: int = 0
    active_users: int = 0
    daily_stats: list[DashboardDailyStat] = []
