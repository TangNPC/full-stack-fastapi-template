from fastapi import APIRouter, HTTPException, Query
from sqlmodel import select, func

from app.api.deps import SessionDep, CurrentUser
from app.models import (
    Platform, PlatformPublic, PlatformsPublic,
    PlatformCreate, PlatformUpdate, Shop,
)

router = APIRouter(prefix="/platforms", tags=["platforms"])


@router.get("", response_model=PlatformsPublic)
def list_platforms(
    session: SessionDep,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    is_active: bool | None = None,
):
    query = select(Platform)
    if is_active is not None:
        query = query.where(Platform.is_active == is_active)
    count = session.exec(select(func.count()).select_from(query.subquery())).one()
    platforms = session.exec(query.offset(skip).limit(limit)).all()
    result = []
    for p in platforms:
        shops_count = session.exec(
            select(func.count()).select_from(Shop).where(Shop.platform_id == p.id)
        ).one()
        result.append(PlatformPublic(
            id=p.id, name=p.name, code=p.code, description=p.description,
            api_base_url=p.api_base_url, is_active=p.is_active,
            shops_count=shops_count,
            created_by_name=p.created_by_user.username if p.created_by_user else None,
            created_at=p.created_at,
        ))
    return PlatformsPublic(data=result, count=count)


@router.get("/{platform_id}", response_model=PlatformPublic)
def get_platform(platform_id: int, session: SessionDep):
    p = session.get(Platform, platform_id)
    if not p:
        raise HTTPException(status_code=404, detail="平台不存在")
    shops_count = session.exec(
        select(func.count()).select_from(Shop).where(Shop.platform_id == p.id)
    ).one()
    return PlatformPublic(
        id=p.id, name=p.name, code=p.code, description=p.description,
        api_base_url=p.api_base_url, is_active=p.is_active,
        shops_count=shops_count,
        created_by_name=p.created_by_user.username if p.created_by_user else None,
        created_at=p.created_at,
    )


@router.post("", response_model=PlatformPublic, status_code=201)
def create_platform(data: PlatformCreate, session: SessionDep, current_user: CurrentUser):
    p = Platform(**data.model_dump(), created_by_id=current_user.id)
    session.add(p)
    session.commit()
    session.refresh(p)
    return PlatformPublic(
        id=p.id, name=p.name, code=p.code, description=p.description,
        api_base_url=p.api_base_url, is_active=p.is_active,
        shops_count=0, created_by_name=current_user.username, created_at=p.created_at,
    )


@router.put("/{platform_id}", response_model=PlatformPublic)
def update_platform(platform_id: int, data: PlatformUpdate, session: SessionDep):
    p = session.get(Platform, platform_id)
    if not p:
        raise HTTPException(status_code=404, detail="平台不存在")
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(p, k, v)
    session.add(p)
    session.commit()
    session.refresh(p)
    shops_count = session.exec(
        select(func.count()).select_from(Shop).where(Shop.platform_id == p.id)
    ).one()
    return PlatformPublic(
        id=p.id, name=p.name, code=p.code, description=p.description,
        api_base_url=p.api_base_url, is_active=p.is_active,
        shops_count=shops_count,
        created_by_name=p.created_by_user.username if p.created_by_user else None,
        created_at=p.created_at,
    )


@router.delete("/{platform_id}", status_code=204)
def delete_platform(platform_id: int, session: SessionDep):
    p = session.get(Platform, platform_id)
    if not p:
        raise HTTPException(status_code=404, detail="平台不存在")
    session.delete(p)
    session.commit()
