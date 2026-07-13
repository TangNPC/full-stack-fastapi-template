from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import has_permission

router = APIRouter(prefix="/system-settings", tags=["system-settings"])
SystemSettingsPermission = Annotated[
    object, Depends(has_permission("settings"))
]
