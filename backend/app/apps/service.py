from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlmodel import select

from app.apps.exceptions import AppNotFound
from app.apps.models import App
from app.apps.schemas import AppCreate, AppPublic, AppUpdate
from app.yd_accounts.models import YDAccount


async def _to_public(app: App, session: AsyncSession) -> AppPublic:
    yd_account = await session.get(YDAccount, app.yd_account_id) if app.yd_account_id else None

    return AppPublic(
        id=app.id,
        name=app.name,
        task_type=app.task_type,
        description=app.description,
        cron_expression=app.cron_expression,
        priority=app.priority,
        timeout=app.timeout,
        config=app.config,
        max_retry_times=app.max_retry_times,
        retry_interval=app.retry_interval,
        enable_notification=app.enable_notification,
        notification_emails=app.notification_emails,
        notification_webhooks=app.notification_webhooks,
        is_active=app.is_active,
        last_run_time=app.last_run_time,
        next_run_time=app.next_run_time,
        created_by_name=app.created_by_user.username if app.created_by_user else None,
        yd_account_id=app.yd_account_id,
        yd_account_name=yd_account.name if yd_account else None,
        yd_account_username=yd_account.username if yd_account else None,
        created_at=app.created_at,
        updated_at=app.updated_at,
    )


async def list_apps(
    session: AsyncSession,
    *,
    skip: int = 0,
    limit: int = 100,
    is_active: bool | None = None,
    task_type: str | None = None,
) -> list[AppPublic]:
    query = select(App).options(
        selectinload(App.created_by_user),
        selectinload(App.yd_account),
    )
    if is_active is not None:
        query = query.where(App.is_active == is_active)
    if task_type:
        query = query.where(App.task_type == task_type)
    query = query.order_by(App.priority.desc(), App.created_at.desc())
    result = await session.execute(query.offset(skip).limit(limit))
    apps = result.scalars().all()
    return [await _to_public(app, session) for app in apps]


async def get_app(session: AsyncSession, app_id: int) -> AppPublic:
    result = await session.execute(
        select(App).where(App.id == app_id).options(
            selectinload(App.created_by_user),
        )
    )
    app = result.scalars().first()
    if not app:
        raise AppNotFound()
    return await _to_public(app, session)


async def create_app(
    session: AsyncSession,
    data: AppCreate,
    created_by_id: int,
) -> AppPublic:
    app = App(**data.model_dump(), created_by_id=created_by_id)
    session.add(app)
    await session.commit()
    await session.refresh(app)
    app = (
        await session.execute(
            select(App).where(App.id == app.id).options(
                selectinload(App.created_by_user),
            )
        )
    ).scalars().first()
    return await _to_public(app, session)


async def update_app(
    session: AsyncSession,
    app_id: int,
    data: AppUpdate,
) -> AppPublic:
    result = await session.execute(
        select(App).where(App.id == app_id).options(
            selectinload(App.created_by_user),
        )
    )
    app = result.scalars().first()
    if not app:
        raise AppNotFound()
    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(app, key, value)
    session.add(app)
    await session.commit()
    await session.refresh(app)
    app = (
        await session.execute(
            select(App).where(App.id == app_id).options(
                selectinload(App.created_by_user),
            )
        )
    ).scalars().first()
    return await _to_public(app, session)


async def delete_app(session: AsyncSession, app_id: int) -> None:
    app = await session.get(App, app_id)
    if not app:
        raise AppNotFound()
    await session.delete(app)
    await session.commit()


async def toggle_active(session: AsyncSession, app_id: int) -> AppPublic:
    result = await session.execute(
        select(App).where(App.id == app_id).options(
            selectinload(App.created_by_user),
        )
    )
    app = result.scalars().first()
    if not app:
        raise AppNotFound()
    app.is_active = not app.is_active
    session.add(app)
    await session.commit()
    await session.refresh(app)
    app = (
        await session.execute(
            select(App).where(App.id == app_id).options(
                selectinload(App.created_by_user),
            )
        )
    ).scalars().first()
    return await _to_public(app, session)
