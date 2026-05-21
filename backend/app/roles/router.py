from fastapi import APIRouter, HTTPException

from app.api.deps import AsyncSessionDep
from app.roles import service
from app.roles.exceptions import RoleNotFound, RoleIsSystemError
from app.roles.schemas import RolePublic, RoleCreate, RoleUpdate

router = APIRouter(prefix="/roles", tags=["roles"])


@router.get("", response_model=list[RolePublic])
async def list_roles(session: AsyncSessionDep):
    return await service.list_roles(session)


@router.get("/{role_id}", response_model=RolePublic)
async def get_role(role_id: int, session: AsyncSessionDep):
    try:
        return await service.get_role(session, role_id)
    except RoleNotFound:
        raise HTTPException(status_code=404, detail="角色不存在")


@router.post("", response_model=RolePublic, status_code=201)
async def create_role(data: RoleCreate, session: AsyncSessionDep):
    try:
        return await service.create_role(session, data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.patch("/{role_id}", response_model=RolePublic)
async def update_role(role_id: int, data: RoleUpdate, session: AsyncSessionDep):
    try:
        return await service.update_role(session, role_id, data)
    except RoleNotFound:
        raise HTTPException(status_code=404, detail="角色不存在")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/{role_id}", status_code=204)
async def delete_role(role_id: int, session: AsyncSessionDep):
    try:
        await service.delete_role(session, role_id)
    except RoleNotFound:
        raise HTTPException(status_code=404, detail="角色不存在")
    except RoleIsSystemError:
        raise HTTPException(status_code=400, detail="系统角色不可删除")
