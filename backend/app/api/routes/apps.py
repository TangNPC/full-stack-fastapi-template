from fastapi import APIRouter, HTTPException, Query
from sqlmodel import select, func

from app.api.deps import SessionDep, CurrentUser
from app.models import (
    App, AppPublic, AppCreate, AppUpdate, Shop, TaskTemplate, YDAccount,
    TaskExecution, AppShopLink,
)

router = APIRouter(prefix="/apps", tags=["apps"])


def _to_public(app: App, session) -> AppPublic:
    shops_count = len(app.shops) if app.shops else 0
    total = session.exec(
        select(func.count()).select_from(TaskExecution).where(TaskExecution.app_id == app.id)
    ).one() or 0
    success = 0
    if total > 0:
        success = session.exec(
            select(func.count()).select_from(TaskExecution).where(
                TaskExecution.app_id == app.id, TaskExecution.status == "success"
            )
        ).one() or 0
    success_rate = round(success / total * 100, 2) if total > 0 else 0

    template = session.get(TaskTemplate, app.template_id) if app.template_id else None
    yd_account = session.get(YDAccount, app.yd_account_id) if app.yd_account_id else None

    return AppPublic(
        id=app.id, name=app.name, task_type=app.task_type, description=app.description,
        cron_expression=app.cron_expression, priority=app.priority, timeout=app.timeout,
        config=app.config, max_retry_times=app.max_retry_times,
        retry_interval=app.retry_interval, enable_notification=app.enable_notification,
        notification_emails=app.notification_emails,
        notification_webhooks=app.notification_webhooks,
        is_active=app.is_active, last_run_time=app.last_run_time,
        next_run_time=app.next_run_time,
        shops_count=shops_count,
        created_by_name=app.created_by_user.username if app.created_by_user else None,
        template_name=template.name if template else None,
        yd_account_id=app.yd_account_id,
        yd_account_name=yd_account.name if yd_account else None,
        yd_account_username=yd_account.username if yd_account else None,
        created_at=app.created_at, updated_at=app.updated_at,
    )


@router.get("", response_model=list[AppPublic])
def list_apps(
    session: SessionDep,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    is_active: bool | None = None,
    task_type: str | None = None,
):
    query = select(App)
    if is_active is not None:
        query = query.where(App.is_active == is_active)
    if task_type:
        query = query.where(App.task_type == task_type)
    query = query.order_by(App.priority.desc(), App.created_at.desc())
    apps = session.exec(query.offset(skip).limit(limit)).all()
    return [_to_public(a, session) for a in apps]


@router.get("/{app_id}", response_model=AppPublic)
def get_app(app_id: int, session: SessionDep):
    app = session.get(App, app_id)
    if not app:
        raise HTTPException(status_code=404, detail="应用不存在")
    return _to_public(app, session)


@router.post("", response_model=AppPublic, status_code=201)
def create_app(data: AppCreate, session: SessionDep, current_user: CurrentUser):
    shop_ids = data.shop_ids
    app_data = {k: v for k, v in data.model_dump().items() if k != "shop_ids"}
    app = App(**app_data, created_by_id=current_user.id)
    session.add(app)
    session.commit()
    session.refresh(app)
    # associate shops
    for shop_id in shop_ids:
        link = AppShopLink(app_id=app.id, shop_id=shop_id)
        session.add(link)
    session.commit()
    session.refresh(app)
    return _to_public(app, session)


@router.put("/{app_id}", response_model=AppPublic)
def update_app(app_id: int, data: AppUpdate, session: SessionDep):
    app = session.get(App, app_id)
    if not app:
        raise HTTPException(status_code=404, detail="应用不存在")
    shop_ids = data.shop_ids
    update_data = {k: v for k, v in data.model_dump(exclude_unset=True).items() if k != "shop_ids"}
    for k, v in update_data.items():
        setattr(app, k, v)
    session.add(app)
    if shop_ids is not None:
        # clear existing links
        existing = session.exec(
            select(AppShopLink).where(AppShopLink.app_id == app_id)
        ).all()
        for link in existing:
            session.delete(link)
        for shop_id in shop_ids:
            session.add(AppShopLink(app_id=app_id, shop_id=shop_id))
    session.commit()
    session.refresh(app)
    return _to_public(app, session)


@router.delete("/{app_id}", status_code=204)
def delete_app(app_id: int, session: SessionDep):
    app = session.get(App, app_id)
    if not app:
        raise HTTPException(status_code=404, detail="应用不存在")
    session.delete(app)
    session.commit()


@router.post("/{app_id}/run", response_model=dict)
def run_app(app_id: int, session: SessionDep, current_user: CurrentUser):
    app = session.get(App, app_id)
    if not app:
        raise HTTPException(status_code=404, detail="应用不存在")
    # Just create a pending execution record
    from datetime import datetime, timezone, date
    shops = app.shops
    if not shops:
        raise HTTPException(status_code=400, detail="应用未关联店铺")
    results = []
    for shop in shops[:1]:  # run on first shop
        exec = TaskExecution(
            app_id=app.id, shop_id=shop.id,
            execution_date=datetime.now(timezone.utc),
            status="pending", executed_by_id=current_user.id,
        )
        session.add(exec)
        session.commit()
        session.refresh(exec)
        results.append({"execution_id": exec.id, "shop_id": shop.id, "status": "pending"})
    return {"success": True, "executions": results}


@router.post("/{app_id}/toggle_active", response_model=AppPublic)
def toggle_active(app_id: int, session: SessionDep):
    app = session.get(App, app_id)
    if not app:
        raise HTTPException(status_code=404, detail="应用不存在")
    app.is_active = not app.is_active
    session.add(app)
    session.commit()
    session.refresh(app)
    return _to_public(app, session)
