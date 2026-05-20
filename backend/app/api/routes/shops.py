from fastapi import APIRouter, HTTPException, Query
from sqlmodel import select, func

from app.api.deps import SessionDep, CurrentUser
from app.models import (
    Shop, ShopPublic, ShopsPublic, ShopCreate, ShopUpdate,
    Platform, App,
)

router = APIRouter(prefix="/shops", tags=["shops"])


def _to_public(shop: Shop, session) -> ShopPublic:
    platform = session.get(Platform, shop.platform_id) if shop.platform_id else None
    tasks_count = len(shop.apps) if shop.apps else 0
    return ShopPublic(
        id=shop.id, name=shop.name, shop_id=shop.shop_id, shop_url=shop.shop_url,
        config=shop.config, is_active=shop.is_active, last_sync_time=shop.last_sync_time,
        platform_id=shop.platform_id,
        platform_name=platform.name if platform else None,
        platform_code=platform.code if platform else None,
        created_by_name=shop.created_by_user.username if shop.created_by_user else None,
        tasks_count=tasks_count, created_at=shop.created_at,
    )


@router.get("", response_model=ShopsPublic)
def list_shops(
    session: SessionDep,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    platform_id: int | None = None,
    is_active: bool | None = None,
):
    query = select(Shop)
    if platform_id is not None:
        query = query.where(Shop.platform_id == platform_id)
    if is_active is not None:
        query = query.where(Shop.is_active == is_active)
    count = session.exec(select(func.count()).select_from(query.subquery())).one()
    shops = session.exec(query.offset(skip).limit(limit)).all()
    result = [_to_public(s, session) for s in shops]
    return ShopsPublic(data=result, count=count)


@router.get("/{shop_id}", response_model=ShopPublic)
def get_shop(shop_id: int, session: SessionDep):
    s = session.get(Shop, shop_id)
    if not s:
        raise HTTPException(status_code=404, detail="店铺不存在")
    return _to_public(s, session)


@router.post("", response_model=ShopPublic, status_code=201)
def create_shop(data: ShopCreate, session: SessionDep, current_user: CurrentUser):
    s = Shop(**data.model_dump(), created_by_id=current_user.id)
    session.add(s)
    session.commit()
    session.refresh(s)
    return _to_public(s, session)


@router.put("/{shop_id}", response_model=ShopPublic)
def update_shop(shop_id: int, data: ShopUpdate, session: SessionDep):
    s = session.get(Shop, shop_id)
    if not s:
        raise HTTPException(status_code=404, detail="店铺不存在")
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(s, k, v)
    session.add(s)
    session.commit()
    session.refresh(s)
    return _to_public(s, session)


@router.delete("/{shop_id}", status_code=204)
def delete_shop(shop_id: int, session: SessionDep):
    s = session.get(Shop, shop_id)
    if not s:
        raise HTTPException(status_code=404, detail="店铺不存在")
    session.delete(s)
    session.commit()
