from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Column, DateTime, JSON, String, Text
from sqlmodel import Field, Relationship, SQLModel

from app.core.time import now_in_app_timezone

if TYPE_CHECKING:
    from app.auth.models import User


def utcnow() -> datetime:
    return now_in_app_timezone()


class ApiToken(SQLModel, table=True):
    __tablename__ = "app_api_token"

    id: int = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="app_user.id", ondelete="CASCADE", index=True)
    name: str = Field(max_length=100)
    token_prefix: str = Field(
        default="",
        sa_column=Column(String(24), index=True, nullable=False),
    )
    hashed_token: str = Field(
        sa_column=Column(String(128), unique=True, index=True, nullable=False)
    )
    permissions: dict[str, bool] = Field(default_factory=dict, sa_column=Column(JSON))
    expires_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    last_used_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    revoked_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"onupdate": utcnow},
    )
    description: str | None = Field(default=None, sa_column=Column(Text))

    user: "User" = Relationship(back_populates="api_tokens")
