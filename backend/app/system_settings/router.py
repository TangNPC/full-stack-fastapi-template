from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import AsyncSessionDep, CurrentUserAsync, has_permission
from app.system_settings import service
from app.system_settings.schemas import (
    ScreenshotSettingsPublic,
    ScreenshotSettingsUpdate,
)

router = APIRouter(prefix="/system-settings", tags=["system-settings"])
SystemSettingsPermission = Annotated[
    object, Depends(has_permission("settings"))
]


@router.get("/screenshot", response_model=ScreenshotSettingsPublic)
async def get_screenshot_settings(
    session: AsyncSessionDep,
    _: SystemSettingsPermission,
    current_user: CurrentUserAsync,
):
    return await service.get_screenshot_settings(session)


@router.patch("/screenshot", response_model=ScreenshotSettingsPublic)
async def update_screenshot_settings(
    data: ScreenshotSettingsUpdate,
    session: AsyncSessionDep,
    _: SystemSettingsPermission,
    current_user: CurrentUserAsync,
):
    try:
        return await service.update_screenshot_settings(session, data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
