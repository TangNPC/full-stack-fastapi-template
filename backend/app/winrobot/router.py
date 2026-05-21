"""影刀 Winrobot API 代理路由"""
from fastapi import APIRouter, Form, HTTPException, Query, UploadFile

from app.api.deps import AsyncSessionDep
from app.winrobot import service

router = APIRouter(prefix="/winrobot", tags=["winrobot"])


@router.get("/apps")
async def get_apps(
    session: AsyncSessionDep,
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
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/shared-apps")
async def get_shared_apps(
    session: AsyncSessionDep,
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
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/recycle-apps")
async def get_recycle_apps(
    session: AsyncSessionDep,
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
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/apps-with-token")
async def get_apps_with_token(data: dict):
    """使用客户端提供的 token 获取影刀应用列表（用于远程下发指令时搜索应用）"""
    token = data.get("token", "")
    if not token:
        raise HTTPException(status_code=400, detail="请提供token")
    page = int(data.get("page", 1))
    size = int(data.get("size", 50))
    name = data.get("name", "")
    try:
        return await service.get_apps_with_token(token, page, size, name)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/migrate")
async def migrate_app(data: dict, session: AsyncSessionDep):
    source_id = data.get("source_yd_account_id")
    target_id = data.get("target_yd_account_id")
    app_id = data.get("app_id")
    app_name = data.get("app_name", "")
    try:
        return await service.migrate_app(
            session, source_id, target_id, app_id, app_name,
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/import-share")
async def import_share_app(data: dict, session: AsyncSessionDep):
    yd_account_id = data.get("yd_account_id")
    share_url = data.get("share_url", "")
    password = data.get("password")
    app_name = data.get("app_name")
    try:
        return await service.import_share_app(
            session, yd_account_id, share_url, password, app_name,
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/upload")
async def upload_app(
    session: AsyncSessionDep,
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
        raise HTTPException(status_code=500, detail=str(e))
