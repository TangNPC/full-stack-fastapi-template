from datetime import datetime

from sqlalchemy import DateTime
from sqlmodel import Field, SQLModel

from app.core.time import now_in_app_timezone


def utcnow() -> datetime:
    return now_in_app_timezone()


class SystemSetting(SQLModel, table=True):
    __tablename__ = "xbot_system_setting"

    key: str = Field(primary_key=True, max_length=100)
    value: str = Field(default="", max_length=1000)
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"onupdate": utcnow},
    )
