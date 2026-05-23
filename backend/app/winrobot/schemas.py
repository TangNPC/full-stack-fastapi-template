from sqlmodel import SQLModel


class WinrobotApp(SQLModel):
    app_id: str
    version_id: str | None = None
    name: str
    description: str | None = None
    icon: str | None = None
    authority: str | None = None
    version_status: str | None = None
    uia_type: str | None = None
    developer_count: int = 0
    develop_version: str | None = None
    current_version: str | None = None
    app_status: str | None = None
    develop_time: str | None = None
    update_time: str | None = None
    lock: bool = False


class WinrobotAppsResponse(SQLModel):
    results: list[WinrobotApp]
    count: int


class WinrobotAppsWithTokenIn(SQLModel):
    token: str
    page: int = 1
    size: int = 50
    name: str = ""


class WinrobotMigrateIn(SQLModel):
    source_yd_account_id: int
    target_yd_account_id: int
    app_id: str
    app_name: str


class WinrobotImportShareIn(SQLModel):
    yd_account_id: int
    share_url: str
    password: str | None = None
    app_name: str | None = None


class WinrobotImportResult(SQLModel):
    app_id: str
    app_name: str
