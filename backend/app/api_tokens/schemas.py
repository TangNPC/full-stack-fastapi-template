from datetime import datetime

from sqlmodel import SQLModel

from app.core.base import CustomModel


class ApiTokenPublic(CustomModel):
    id: int
    name: str
    token_prefix: str
    permissions: dict[str, bool] = {}
    description: str | None = None
    expires_at: datetime | None = None
    last_used_at: datetime | None = None
    revoked_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class ApiTokenCreate(SQLModel):
    name: str
    permissions: dict[str, bool]
    description: str | None = None
    expires_in_days: int | None = None


class ApiTokenCreateResult(CustomModel):
    token: str
    item: ApiTokenPublic
