from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import DateTime, Column, String, Text
from sqlmodel import Field, Relationship, SQLModel
from app.core.time import now_in_app_timezone

if TYPE_CHECKING:
    from app.apps.models import App
    from app.auth.models import User

from app.core.config import settings
from app.crypto import decrypt_storage


def utcnow() -> datetime:
    return now_in_app_timezone()


class YDAccountBase(SQLModel):
    name: str = Field(max_length=100)
    username: str = Field(max_length=200)
    status: str = Field(default="offline", max_length=20)
    last_login: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    is_default: bool = False


class YDAccount(YDAccountBase, table=True):
    __tablename__ = "xbot_yd_account"

    id: int = Field(default=None, primary_key=True)
    password: str = Field(sa_column=Column(String(500)))
    access_token: str = Field(default="", sa_column=Column(Text))
    refresh_token: str = Field(default="", sa_column=Column(Text))
    token_expires_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    created_by_id: int | None = Field(default=None, foreign_key="xbot_user.id", ondelete="SET NULL")
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"onupdate": utcnow},
    )

    created_by_user: Optional["User"] = Relationship(back_populates="yd_accounts")
    apps: list["App"] = Relationship(back_populates="yd_account")

    def get_decrypted_password(self) -> str:
        if not self.password:
            return ""
        try:
            return decrypt_storage(self.password, settings.storage_secret)
        except Exception:
            return self.password
