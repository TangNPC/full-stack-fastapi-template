from datetime import datetime

from pydantic import EmailStr
from sqlmodel import SQLModel

from app.core.base import CustomModel


class UserBase(CustomModel):
    username: str = ""
    email: str = ""
    is_active: bool = True
    is_superuser: bool = False
    is_staff: bool = False


class UserCreate(UserBase):
    username: str
    password: str


class UserUpdate(SQLModel):
    username: str | None = None
    email: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    is_active: bool | None = None
    is_staff: bool | None = None
    is_superuser: bool | None = None
    password: str | None = None


class UserPublic(UserBase):
    id: int
    first_name: str = ""
    last_name: str = ""
    date_joined: datetime | None = None
    role_name: str | None = None
    permissions: dict | None = None


class UsersPublic(SQLModel):
    data: list[UserPublic]
    count: int


class ChangePasswordIn(SQLModel):
    old_password: str
    new_password: str
    new_password2: str


class Token(SQLModel):
    access_token: str
    refresh_token: str | None = None
    token_type: str = "bearer"


class TokenPayload(SQLModel):
    sub: str | None = None


class Message(SQLModel):
    message: str


class NewPassword(SQLModel):
    token: str
    new_password: str


class LoginIn(SQLModel):
    username: str
    password: str


class UserPermissionsOut(CustomModel):
    id: int
    username: str
    email: str
    first_name: str = ""
    last_name: str = ""
    date_joined: datetime | None = None
    role_name: str | None = None
    permissions: dict = {}
    default_route: str = "/login"


class UserWithRoleOut(CustomModel):
    id: int
    username: str
    email: str
    is_staff: bool
    is_active: bool
    role_id: int | None = None
    role_name: str | None = None
    date_joined: datetime | None = None


class AssignRoleSuccess(SQLModel):
    success: bool = True
