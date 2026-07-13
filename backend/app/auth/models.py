from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Column, DateTime, String
from sqlmodel import Field, Relationship, SQLModel

from app.core.time import now_in_app_timezone

if TYPE_CHECKING:
    from app.api_tokens.models import ApiToken
    from app.login_records.models import LoginRecord
    from app.roles.models import UserProfile


def utcnow() -> datetime:
    return now_in_app_timezone()


class User(SQLModel, table=True):
    __tablename__ = "app_user"

    id: int = Field(default=None, primary_key=True)
    username: str = Field(unique=True, index=True, max_length=150)
    email: str = Field(default="", max_length=254)
    hashed_password: str = Field(sa_column=Column(String(128)))
    is_active: bool = True
    is_superuser: bool = False
    is_staff: bool = False
    first_name: str = Field(default="", max_length=150)
    last_name: str = Field(default="", max_length=150)
    date_joined: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"onupdate": utcnow},
    )

    profile: Optional["UserProfile"] = Relationship(
        back_populates="user",
        sa_relationship_kwargs={"uselist": False},
    )
    api_tokens: list["ApiToken"] = Relationship(back_populates="user")
    login_records: list["LoginRecord"] = Relationship(back_populates="user")
