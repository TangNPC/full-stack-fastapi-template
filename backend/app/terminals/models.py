from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import DateTime
from sqlmodel import Field, Relationship, SQLModel
from app.core.time import now_in_app_timezone

if TYPE_CHECKING:
    from app.auth.models import User


def utcnow() -> datetime:
    return now_in_app_timezone()


class TerminalTokenBase(SQLModel):
    name: str = Field(max_length=200)
    token: str = Field(unique=True, max_length=64)
    is_active: bool = True
    last_used_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    bind_machine: str | None = Field(default=None, max_length=128)


class TerminalToken(TerminalTokenBase, table=True):
    __tablename__ = "xbot_terminal_token"

    id: int = Field(default=None, primary_key=True)
    created_by_id: int | None = Field(default=None, foreign_key="xbot_user.id", ondelete="SET NULL")
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"onupdate": utcnow},
    )

    created_by_user: Optional["User"] = Relationship(back_populates="terminal_tokens")
