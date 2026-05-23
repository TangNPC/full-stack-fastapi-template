from datetime import datetime

from sqlmodel import SQLModel

from app.core.base import CustomModel


class RolePublic(CustomModel):
    id: int
    name: str
    description: str | None = None
    is_system: bool = False
    permissions: dict = {}
    users_count: int = 0
    created_at: datetime | None = None
    updated_at: datetime | None = None


class RolesPublic(SQLModel):
    data: list[RolePublic]
    count: int


class RoleCreate(SQLModel):
    name: str
    description: str | None = None
    permissions: dict = {}


class RoleUpdate(SQLModel):
    name: str | None = None
    description: str | None = None
    permissions: dict | None = None


class AssignRoleIn(SQLModel):
    role_id: int | None = None
