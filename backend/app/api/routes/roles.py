from fastapi import APIRouter, HTTPException
from sqlmodel import select, func
from pydantic import BaseModel

from app.api.deps import SessionDep, CurrentUser
from app.models import (
    Role, RolePublic, RoleCreate, RoleUpdate, UserProfile, FEATURE_PERMISSIONS,
)

router = APIRouter(prefix="/roles", tags=["roles"])


@router.get("", response_model=list[RolePublic])
def list_roles(session: SessionDep):
    roles = session.exec(select(Role).order_by(Role.created_at.desc())).all()
    result = []
    for r in roles:
        users_count = session.exec(
            select(func.count()).select_from(UserProfile).where(UserProfile.role_id == r.id)
        ).one()
        result.append(RolePublic(
            id=r.id, name=r.name, description=r.description, is_system=r.is_system,
            permissions=r.permissions, users_count=users_count,
            created_at=r.created_at, updated_at=r.updated_at,
        ))
    return result


@router.get("/{role_id}", response_model=RolePublic)
def get_role(role_id: int, session: SessionDep):
    r = session.get(Role, role_id)
    if not r:
        raise HTTPException(status_code=404, detail="角色不存在")
    users_count = session.exec(
        select(func.count()).select_from(UserProfile).where(UserProfile.role_id == r.id)
    ).one()
    return RolePublic(
        id=r.id, name=r.name, description=r.description, is_system=r.is_system,
        permissions=r.permissions, users_count=users_count,
        created_at=r.created_at, updated_at=r.updated_at,
    )


@router.post("", response_model=RolePublic, status_code=201)
def create_role(data: RoleCreate, session: SessionDep):
    # validate permissions keys
    allowed = set(FEATURE_PERMISSIONS.keys())
    for key in data.permissions:
        if key not in allowed:
            raise HTTPException(status_code=400, detail=f"未知权限: {key}")
    r = Role(name=data.name, description=data.description, permissions=data.permissions)
    session.add(r)
    session.commit()
    session.refresh(r)
    return RolePublic(
        id=r.id, name=r.name, description=r.description, is_system=r.is_system,
        permissions=r.permissions, users_count=0,
        created_at=r.created_at, updated_at=r.updated_at,
    )


@router.patch("/{role_id}", response_model=RolePublic)
def update_role(role_id: int, data: RoleUpdate, session: SessionDep):
    r = session.get(Role, role_id)
    if not r:
        raise HTTPException(status_code=404, detail="角色不存在")
    if data.permissions is not None:
        allowed = set(FEATURE_PERMISSIONS.keys())
        for key in data.permissions:
            if key not in allowed:
                raise HTTPException(status_code=400, detail=f"未知权限: {key}")
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(r, k, v)
    session.add(r)
    session.commit()
    session.refresh(r)
    users_count = session.exec(
        select(func.count()).select_from(UserProfile).where(UserProfile.role_id == r.id)
    ).one()
    return RolePublic(
        id=r.id, name=r.name, description=r.description, is_system=r.is_system,
        permissions=r.permissions, users_count=users_count,
        created_at=r.created_at, updated_at=r.updated_at,
    )


@router.delete("/{role_id}", status_code=204)
def delete_role(role_id: int, session: SessionDep):
    r = session.get(Role, role_id)
    if not r:
        raise HTTPException(status_code=404, detail="角色不存在")
    if r.is_system:
        raise HTTPException(status_code=400, detail="系统角色不可删除")
    session.delete(r)
    session.commit()
