from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.deps import AsyncSessionDep, CurrentUserAsync, has_permission
from app.apps import service
from app.apps.dependencies import AppById
from app.apps.exceptions import AppNotFound
from app.apps.schemas import AppCreate, AppPublic, AppUpdate

router = APIRouter(prefix="/apps", tags=["apps"])
AppsPermission = Annotated[object, Depends(has_permission("apps"))]


@router.get("", response_model=list[AppPublic])
async def list_apps(
    session: AsyncSessionDep,
    _: AppsPermission,
    current_user: CurrentUserAsync,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    is_active: bool | None = None,
    task_type: str | None = None,
):
    return await service.list_apps(
        session,
        skip=skip,
        limit=limit,
        is_active=is_active,
        task_type=task_type,
    )


@router.get("/{app_id}", response_model=AppPublic)
async def get_app(
    app: AppById,
    session: AsyncSessionDep,
    _: AppsPermission,
    current_user: CurrentUserAsync,
):
    return await service._to_public(app, session)


@router.post("", response_model=AppPublic, status_code=201)
async def create_app(
    data: AppCreate,
    session: AsyncSessionDep,
    _: AppsPermission,
    current_user: CurrentUserAsync,
):
    return await service.create_app(session, data, current_user.id)


@router.put("/{app_id}", response_model=AppPublic)
async def update_app(
    app_id: int,
    data: AppUpdate,
    session: AsyncSessionDep,
    _: AppsPermission,
    current_user: CurrentUserAsync,
):
    try:
        return await service.update_app(session, app_id, data)
    except AppNotFound:
        raise HTTPException(status_code=404, detail="App not found")


@router.delete("/{app_id}", status_code=204)
async def delete_app(
    app_id: int,
    session: AsyncSessionDep,
    _: AppsPermission,
    current_user: CurrentUserAsync,
):
    try:
        await service.delete_app(session, app_id)
    except AppNotFound:
        raise HTTPException(status_code=404, detail="App not found")


@router.post("/{app_id}/toggle_active", response_model=AppPublic)
async def toggle_active(
    app_id: int,
    session: AsyncSessionDep,
    _: AppsPermission,
    current_user: CurrentUserAsync,
):
    try:
        return await service.toggle_active(session, app_id)
    except AppNotFound:
        raise HTTPException(status_code=404, detail="App not found")
