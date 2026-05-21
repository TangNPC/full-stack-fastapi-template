from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import JSON, Column, DateTime, Text
from sqlmodel import Field, Relationship, SQLModel

from app.core.time import now_in_app_timezone

if TYPE_CHECKING:
    from app.auth.models import User
    from app.yd_accounts.models import YDAccount


def utcnow() -> datetime:
    return now_in_app_timezone()


class AppBase(SQLModel):
    name: str = Field(max_length=200)
    task_type: str = Field(default="custom", max_length=50)
    description: str | None = Field(default=None, sa_column=Column(Text))
    cron_expression: str = Field(default="", max_length=100)
    priority: int = Field(default=2)
    timeout: int = Field(default=300)
    config: dict = Field(default_factory=dict, sa_column=Column(JSON))
    max_retry_times: int = Field(default=3)
    retry_interval: int = Field(default=300)
    enable_notification: bool = False
    notification_emails: str = Field(default="", max_length=1000)
    notification_webhooks: str = Field(default="", max_length=1000)
    is_active: bool = True
    last_run_time: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    next_run_time: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))


class App(AppBase, table=True):
    __tablename__ = "xbot_app"

    id: int = Field(default=None, primary_key=True)
    yd_account_id: int | None = Field(default=None, foreign_key="xbot_yd_account.id", ondelete="SET NULL")
    created_by_id: int | None = Field(default=None, foreign_key="xbot_user.id", ondelete="SET NULL")
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"onupdate": utcnow},
    )

    yd_account: Optional["YDAccount"] = Relationship(back_populates="apps")
    created_by_user: Optional["User"] = Relationship(back_populates="apps")
