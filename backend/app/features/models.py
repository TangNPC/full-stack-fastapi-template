from datetime import datetime
from typing import Optional

from sqlalchemy import Column, DateTime, String, Text
from sqlmodel import Field, SQLModel

from app.core.time import now_in_app_timezone


def utcnow() -> datetime:
    return now_in_app_timezone()


class FeatureBase(SQLModel):
    key: str = Field(primary_key=True, max_length=100)
    title: str = Field(max_length=100)
    description: str | None = Field(default=None, sa_column=Column(Text))
    path: str | None = Field(default=None, max_length=255)
    icon: str | None = Field(default=None, max_length=50)
    parent_key: str | None = Field(
        default=None,
        foreign_key="app_feature.key",
        max_length=100,
        ondelete="SET NULL",
    )
    permission_key: str | None = Field(default=None, max_length=100)
    nav_location: str | None = Field(default=None, max_length=20)
    sort_order: int = 0
    visible: bool = True
    is_group: bool = False
    show_in_role_editor: bool = True


class Feature(FeatureBase, table=True):
    __tablename__ = "app_feature"

    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"onupdate": utcnow},
    )


DEFAULT_FEATURE_DEFINITIONS: list[dict[str, object]] = [
    {
        "key": "dashboard",
        "title": "首页",
        "path": "/",
        "icon": "LayoutDashboard",
        "permission_key": "dashboard",
        "nav_location": "main",
        "sort_order": 10,
        "is_group": False,
        "show_in_role_editor": True,
    },
    {
        "key": "system_management",
        "title": "系统管理",
        "icon": "Shield",
        "sort_order": 20,
        "is_group": True,
        "show_in_role_editor": True,
    },
    {
        "key": "user_management",
        "title": "用户管理",
        "path": "/admin",
        "parent_key": "system_management",
        "permission_key": "user_management",
        "nav_location": "main",
        "sort_order": 21,
        "is_group": False,
        "show_in_role_editor": True,
    },
    {
        "key": "login_records",
        "title": "登录记录",
        "path": "/login-records",
        "parent_key": "system_management",
        "permission_key": "user_management",
        "nav_location": "main",
        "sort_order": 22,
        "is_group": False,
        "show_in_role_editor": False,
    },
    {
        "key": "role_management",
        "title": "角色管理",
        "path": "/roles",
        "parent_key": "system_management",
        "permission_key": "role_management",
        "nav_location": "main",
        "sort_order": 23,
        "is_group": False,
        "show_in_role_editor": True,
    },
    {
        "key": "account_group",
        "title": "账户设置",
        "sort_order": 30,
        "is_group": True,
        "show_in_role_editor": True,
    },
    {
        "key": "account",
        "title": "账户设置",
        "path": "/settings",
        "icon": "UserCog",
        "parent_key": "account_group",
        "permission_key": "account",
        "nav_location": "project",
        "sort_order": 31,
        "is_group": False,
        "show_in_role_editor": True,
    },
    {
        "key": "settings",
        "title": "系统设置",
        "path": "/system-settings",
        "icon": "Settings",
        "parent_key": "account_group",
        "permission_key": "settings",
        "nav_location": "project",
        "sort_order": 32,
        "is_group": False,
        "show_in_role_editor": True,
    },
    {
        "key": "api_tokens",
        "title": "API 令牌",
        "path": "/api-tokens",
        "icon": "KeyRound",
        "parent_key": "account_group",
        "permission_key": "api_tokens",
        "nav_location": "project",
        "sort_order": 33,
        "is_group": False,
        "show_in_role_editor": True,
    },
]
