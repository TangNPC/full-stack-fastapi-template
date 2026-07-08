from datetime import datetime

from pydantic import ConfigDict
from sqlmodel import SQLModel

from app.core.base import CustomModel


class TerminalClientInfo(SQLModel):
    clientId: str
    clientName: str = ""
    hostname: str = ""
    os: str = ""
    version: str = ""
    ip: str = ""
    tokenName: str = ""
    tokenValue: str = ""
    status: str = "online"
    lastHeartbeat: float | None = None
    lastLogTime: float | None = None
    engineStatus: dict | None = None


class ClientLogEntry(CustomModel):
    model_config = ConfigDict(populate_by_name=True, extra="allow")

    clientId: str | None = None
    timestamp: int | None = None
    level: str | None = None
    message: str | None = None


class ClientLogsResponse(SQLModel):
    clientId: str
    logs: list[ClientLogEntry]


class DispatchCommandIn(SQLModel):
    clientId: str
    appId: str = ""
    appName: str = ""
    commandId: str = ""
    params: dict = {}


class DispatchCommandResponse(SQLModel):
    success: bool
    error: str | None = None


class KickByTokenIn(SQLModel):
    token: str


class KickByTokenResponse(SQLModel):
    success: bool
    kicked: list[str] = []


class ClientExecutionPublic(CustomModel):
    id: int
    client_id: str
    client_name: str
    app_id: str
    app_name: str
    params: dict = {}
    status: str
    started_at: datetime | None = None
    finished_at: datetime | None = None
    duration: int | None = None
    result_message: str | None = None
    extra_info: str | None = None
    created_at: datetime | None = None


class ClientExecutionListResponse(CustomModel):
    items: list[ClientExecutionPublic]
    total: int


class ClientExecutionLogPublic(CustomModel):
    id: int
    execution_id: int
    message: str
    created_at: datetime | None = None


class ClientExecutionLogWindowResponse(CustomModel):
    logs: list[ClientExecutionLogPublic]
    total: int
    window_start: int
    window_end: int
    has_more_before: bool
    has_more_after: bool


class ClientExecutionLogSearchMatch(CustomModel):
    id: int
    execution_id: int
    position: int
    created_at: datetime | None = None


class ClientExecutionLogSearchResponse(CustomModel):
    query: str
    total_logs: int
    total_matches: int
    matches: list[ClientExecutionLogSearchMatch]


class DeleteClientExecutionResponse(SQLModel):
    success: bool = True


class AppTimezoneResponse(CustomModel):
    timezone: str
