from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import AsyncSessionDep, CurrentUserAsync, has_permission
from app.auth import service
from app.auth.schemas import (
    AssignRoleSuccess,
    Message,
    UserCreate,
    UserUpdate,
    UserWithRoleOut,
)
from app.roles.schemas import AssignRoleIn

router = APIRouter(prefix="/users", tags=["users"])
UserManagementPermission = Annotated[
    object, Depends(has_permission("user_management"))
]


@router.get("", response_model=list[UserWithRoleOut])
async def list_users(
    session: AsyncSessionDep,
    _: UserManagementPermission,
    current_user: CurrentUserAsync,
):
    return await service.list_users(session)


@router.post("", response_model=UserWithRoleOut, status_code=201)
async def create_user(
    data: UserCreate,
    session: AsyncSessionDep,
    _: UserManagementPermission,
    current_user: CurrentUserAsync,
):
    return await service.create_user(session, data)


@router.patch("/{user_id}", response_model=UserWithRoleOut)
async def update_user(
    user_id: int,
    data: UserUpdate,
    session: AsyncSessionDep,
    _: UserManagementPermission,
    current_user: CurrentUserAsync,
):
    try:
        return await service.update_user(session, user_id, data)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=404, detail="用户不存在")


@router.delete("/{user_id}", response_model=Message)
async def delete_user(
    user_id: int,
    session: AsyncSessionDep,
    _: UserManagementPermission,
    current_user: CurrentUserAsync,
):
    try:
        return await service.delete_user(session, user_id)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=404, detail="用户不存在")


@router.post("/{user_id}/assign-role", response_model=AssignRoleSuccess)
async def assign_role(
    user_id: int,
    data: AssignRoleIn,
    session: AsyncSessionDep,
    _: UserManagementPermission,
    current_user: CurrentUserAsync,
):
    try:
        return await service.assign_role(session, user_id, data.role_id)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=404, detail="用户不存在")
