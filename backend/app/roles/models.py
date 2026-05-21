from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import DateTime, Column, Text, JSON
from sqlmodel import Field, Relationship, SQLModel
from app.core.time import now_in_app_timezone

if TYPE_CHECKING:
    from app.auth.models import User


def utcnow() -> datetime:
    return now_in_app_timezone()


FEATURE_PERMISSIONS = {
    "dashboard": "首页",
    "yd_accounts": "账号管理",
    "apps": "应用管理",
    "dispatch": "指令下发",
    "remote": "终端管理",
    "work_queue": "工作队列",
    "account": "账户设置",
    "settings": "系统设置",
    "user_management": "用户管理",
    "role_management": "角色管理",
}


class RoleBase(SQLModel):
    name: str = Field(unique=True, max_length=100)
    description: str | None = Field(default=None, sa_column=Column(Text))
    is_system: bool = False
    permissions: dict = Field(default_factory=dict, sa_column=Column(JSON))


class Role(RoleBase, table=True):
    __tablename__ = "xbot_role"

    id: int = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"onupdate": utcnow},
    )

    users: list["UserProfile"] = Relationship(back_populates="role")


class UserProfile(SQLModel, table=True):
    __tablename__ = "xbot_user_profile"

    id: int = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="xbot_user.id", unique=True, ondelete="CASCADE")
    role_id: int | None = Field(default=None, foreign_key="xbot_role.id", ondelete="SET NULL")
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"onupdate": utcnow},
    )

    user: "User" = Relationship(back_populates="profile")
    role: Role | None = Relationship(back_populates="users")
