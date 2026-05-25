from fastapi import APIRouter

from app.core.config import settings
from app.ws.schemas import AppTimezoneResponse


router = APIRouter(prefix="/utils", tags=["utils"])


@router.get("/health-check/")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/app-timezone/", response_model=AppTimezoneResponse)
def get_app_timezone() -> AppTimezoneResponse:
    return AppTimezoneResponse(timezone=settings.APP_TIMEZONE)
