"""影刀 Winrobot API 代理路由"""
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Query, UploadFile

from app.api.deps import AsyncSessionDep, CurrentUserAsync, has_permission
from app.winrobot.exceptions import (
    WinrobotAuthError,
    WinrobotBadRequest,
    WinrobotExternalError,
)
from app.winrobot import service
from app.winrobot.schemas import (
    WinrobotAppsResponse,
    WinrobotAppsWithTokenIn,
    WinrobotImportResult,
    WinrobotImportShareIn,
    WinrobotMigrateIn,
)

router = APIRouter(prefix="/winrobot", tags=["winrobot"])
AppsPermission = Annotated[object, Depends(has_permission("apps"))]


def _translate_winrobot_error(exc: Exception) -> HTTPException:
    if isinstance(exc, WinrobotBadRequest):
        return HTTPException(status_code=400, detail=str(exc))
    if isinstance(exc, WinrobotAuthError):
        return HTTPException(status_code=401, detail=str(exc))
    if isinstance(exc, WinrobotExternalError):
        return HTTPException(status_code=502, detail=str(exc))
    return HTTPException(status_code=500, detail=str(exc))


@router.get("/apps", response_model=WinrobotAppsResponse)
async def get_apps(
    session: AsyncSessionDep,
    _: AppsPermission,
    current_user: CurrentUserAsync,
    yd_account_id: int = Query(...),
    page: int = Query(1, ge=1),
    size: int = Query(30, ge=1, le=100),
    name: str = Query(""),
):
    try:
        return await service.get_apps(session, yd_account_id, page, size, name)
    except HTTPException:
        raise
    except Exception as e:
        raise _translate_winrobot_error(e)


@router.get("/shared-apps", response_model=WinrobotAppsResponse)
async def get_shared_apps(
    session: AsyncSessionDep,
    _: AppsPermission,
    current_user: CurrentUserAsync,
    yd_account_id: int = Query(...),
    page: int = Query(1, ge=1),
    size: int = Query(30, ge=1, le=100),
    name: str = Query(""),
):
    try:
        return await service.get_shared_apps(session, yd_account_id, page, size, name)
    except HTTPException:
        raise
    except Exception as e:
        raise _translate_winrobot_error(e)


@router.get("/recycle-apps", response_model=WinrobotAppsResponse)
async def get_recycle_apps(
    session: AsyncSessionDep,
    _: AppsPermission,
    current_user: CurrentUserAsync,
    yd_account_id: int = Query(...),
    page: int = Query(1, ge=1),
    size: int = Query(30, ge=1, le=100),
    name: str = Query(""),
):
    try:
        return await service.get_recycle_apps(session, yd_account_id, page, size, name)
    except HTTPException:
        raise
    except Exception as e:
        raise _translate_winrobot_error(e)


@router.post("/apps-with-token", response_model=WinrobotAppsResponse)
async def get_apps_with_token(
    data: WinrobotAppsWithTokenIn,
    _: AppsPermission,
    current_user: CurrentUserAsync,
):
    """使用客户端提供的 token 获取影刀应用列表（用于远程下发指令时搜索应用）"""
    token = data.token
    if not token:
        raise HTTPException(status_code=400, detail="请提供token")
    page = data.page
    size = data.size
    name = data.name
    try:
        return await service.get_apps_with_token(token, page, size, name)
    except HTTPException:
        raise
    except Exception as e:
        raise _translate_winrobot_error(e)


@router.post("/migrate", response_model=WinrobotImportResult)
async def migrate_app(
    data: WinrobotMigrateIn,
    session: AsyncSessionDep,
    _: AppsPermission,
    current_user: CurrentUserAsync,
):
    try:
        return await service.migrate_app(
            session,
            data.source_yd_account_id,
            data.target_yd_account_id,
            data.app_id,
            data.app_name,
        )
    except HTTPException:
        raise
    except Exception as e:
        raise _translate_winrobot_error(e)


@router.post("/import-share", response_model=WinrobotImportResult)
async def import_share_app(
    data: WinrobotImportShareIn,
    session: AsyncSessionDep,
    _: AppsPermission,
    current_user: CurrentUserAsync,
):
    try:
        return await service.import_share_app(
            session,
            data.yd_account_id,
            data.share_url,
            data.password,
            data.app_name,
        )
    except HTTPException:
        raise
    except Exception as e:
        raise _translate_winrobot_error(e)


@router.post("/upload", response_model=WinrobotImportResult)
async def upload_app(
    session: AsyncSessionDep,
    _: AppsPermission,
    current_user: CurrentUserAsync,
    yd_account_id: int = Form(...),
    file: UploadFile = None,
    app_name: str = Form(""),
):
    if not file:
        raise HTTPException(status_code=400, detail="缺少应用文件")
    try:
        return await service.upload_app(session, yd_account_id, file, app_name)
    except HTTPException:
        raise
    except Exception as e:
        raise _translate_winrobot_error(e)
