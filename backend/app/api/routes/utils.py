from fastapi import APIRouter
from sqlmodel import SQLModel

from app.core.config import settings


class AppTimezoneResponse(SQLModel):
    timezone: str


router = APIRouter(prefix="/utils", tags=["utils"])


@router.get("/health-check/")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/app-timezone/", response_model=AppTimezoneResponse)
def get_app_timezone() -> AppTimezoneResponse:
    return AppTimezoneResponse(timezone=settings.APP_TIMEZONE)
