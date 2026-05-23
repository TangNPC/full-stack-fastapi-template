from datetime import datetime

from sqlmodel import SQLModel

from app.core.base import CustomModel


class TerminalTokenPublic(CustomModel):
    id: int
    name: str
    token: str
    is_active: bool = True
    last_used_at: datetime | None = None
    bind_machine: str | None = None
    created_by_name: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class TerminalTokensPublic(SQLModel):
    data: list[TerminalTokenPublic]
    count: int


class TerminalTokenCreate(SQLModel):
    name: str


class TerminalTokenUpdate(SQLModel):
    name: str | None = None
    is_active: bool | None = None


class TerminalTokenVerifyIn(SQLModel):
    token: str
    clientId: str | None = None


class TerminalTokenVerifyResponse(SQLModel):
    valid: bool
    name: str | None = None
    bind_machine: str | None = None
    message: str | None = None
