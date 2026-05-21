from datetime import datetime

from sqlmodel import SQLModel

from app.core.base import CustomModel


class YDAccountPublic(CustomModel):
    id: int
    name: str
    username: str
    status: str = "offline"
    last_login: datetime | None = None
    is_default: bool = False
    access_token: str = ""
    token_expires_at: datetime | None = None
    created_by_name: str | None = None
    created_at: datetime | None = None


class YDAccountsPublic(SQLModel):
    data: list[YDAccountPublic]
    count: int


class YDAccountCreate(SQLModel):
    name: str = ""
    account: str = ""
    username: str = ""
    password: str


class YDAccountUpdate(SQLModel):
    name: str | None = None
    username: str | None = None
    password: str | None = None
