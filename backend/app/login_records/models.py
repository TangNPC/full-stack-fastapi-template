from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Column, DateTime, String, Text
from sqlmodel import Field, Relationship, SQLModel

from app.core.time import now_in_app_timezone

if TYPE_CHECKING:
    from app.auth.models import User


def utcnow() -> datetime:
    return now_in_app_timezone()


class LoginRecord(SQLModel, table=True):
    __tablename__ = "xbot_login_record"

    id: int = Field(default=None, primary_key=True)
    user_id: int | None = Field(
        default=None,
        foreign_key="xbot_user.id",
        index=True,
        ondelete="SET NULL",
    )
    username: str = Field(sa_column=Column(String(150), nullable=False, index=True))
    ip_address: str = Field(sa_column=Column(String(64), nullable=False, default=""))
    user_agent: str = Field(sa_column=Column(Text, nullable=False, default=""))
    logged_in_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
        index=True,
    )
    created_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
    )

    user: Optional["User"] = Relationship(back_populates="login_records")
