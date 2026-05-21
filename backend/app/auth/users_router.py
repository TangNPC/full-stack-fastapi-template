from fastapi import APIRouter, HTTPException

from app.api.deps import AsyncSessionDep
from app.auth import service
from app.auth.schemas import UserCreate, UserUpdate, Message
from app.roles.schemas import AssignRoleIn

router = APIRouter(prefix="/users", tags=["users"])


@router.get("")
async def list_users(session: AsyncSessionDep):
    return await service.list_users(session)


@router.post("", status_code=201)
async def create_user(data: UserCreate, session: AsyncSessionDep):
    return await service.create_user(session, data)


@router.patch("/{user_id}")
async def update_user(user_id: int, data: UserUpdate, session: AsyncSessionDep):
    try:
        return await service.update_user(session, user_id, data)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=404, detail="用户不存在")


@router.delete("/{user_id}", response_model=Message)
async def delete_user(user_id: int, session: AsyncSessionDep):
    try:
        return await service.delete_user(session, user_id)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=404, detail="用户不存在")


@router.post("/{user_id}/assign-role", response_model=dict)
async def assign_role(user_id: int, data: AssignRoleIn, session: AsyncSessionDep):
    try:
        return await service.assign_role(session, user_id, data.role_id)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=404, detail="用户不存在")
