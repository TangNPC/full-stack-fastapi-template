from datetime import datetime

from sqlmodel import SQLModel

from app.core.base import CustomModel


class ScreenshotSettingsPublic(CustomModel):
    jpeg_quality: int
    updated_at: datetime | None = None


class ScreenshotSettingsUpdate(SQLModel):
    jpeg_quality: int
