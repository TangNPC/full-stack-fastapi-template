from datetime import datetime

from sqlalchemy import JSON, Column, DateTime, Text
from sqlmodel import Field, SQLModel

from app.core.time import now_in_app_timezone


def utcnow() -> datetime:
    return now_in_app_timezone()


class ClientExecution(SQLModel, table=True):
    """Execution record from a remote terminal client via WebSocket."""

    __tablename__ = "xbot_client_execution"

    id: int = Field(default=None, primary_key=True)
    client_id: str = Field(max_length=255, index=True)
    client_name: str = Field(default="", max_length=255)
    app_id: str = Field(default="", max_length=255)
    app_name: str = Field(default="", max_length=255)
    params: dict = Field(default_factory=dict, sa_column=Column(JSON))
    status: str = Field(default="running", max_length=20)
    started_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    finished_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    duration: int | None = None
    result_message: str | None = Field(default=None, sa_column=Column(Text))
    extra_info: str | None = Field(default=None, sa_column=Column(Text))
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))


class ClientExecutionLog(SQLModel, table=True):
    """Log entry for a client execution."""

    __tablename__ = "xbot_client_execution_log"

    id: int = Field(default=None, primary_key=True)
    execution_id: int = Field(foreign_key="xbot_client_execution.id", ondelete="CASCADE")
    message: str = Field(sa_column=Column(Text))
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
