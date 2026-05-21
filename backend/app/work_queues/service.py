from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.core.time import now_in_app_timezone
from app.work_queues.exceptions import (
    QueueItemNotFound, QueueNotFound, QueueItemAlreadyClaimed,
)
from app.work_queues.models import WorkQueue, WorkQueueItem
from app.work_queues.schemas import (
    WorkQueuePublic, WorkQueueCreate, WorkQueueUpdate,
    WorkQueueItemPublic, WorkQueueItemCreate,
    WorkQueueItemBatchCreate, WorkQueueItemClaim, WorkQueueItemComplete,
    WorkQueueItemFail, WorkQueueItemHold, WorkQueueItemReenqueue,
)


# ── Queue items ────────────────────────────────────────────────────────

async def list_items(
    session: AsyncSession,
    queue_id: int | None = None,
    status: str | None = None,
    skip: int = 0,
    limit: int = 100,
) -> list[WorkQueueItemPublic]:
    query = select(WorkQueueItem)
    if queue_id:
        query = query.where(WorkQueueItem.queue_id == queue_id)
    if status:
        query = query.where(WorkQueueItem.status == status)
    query = query.order_by(WorkQueueItem.priority.desc(), WorkQueueItem.created_at.desc())
    result = await session.execute(query.offset(skip).limit(limit))
    return result.scalars().all()  # type: ignore[return-value]


async def create_item(
    session: AsyncSession, data: WorkQueueItemCreate,
) -> WorkQueueItemPublic:
    q = await session.get(WorkQueue, data.queue_id)
    if not q:
        raise QueueNotFound()
    item = WorkQueueItem(**data.model_dump())
    session.add(item)
    q.total_items = (q.total_items or 0) + 1
    q.pending_items = (q.pending_items or 0) + 1
    session.add(q)
    await session.commit()
    await session.refresh(item)
    return item  # type: ignore[return-value]


async def batch_create_items(
    session: AsyncSession, data: WorkQueueItemBatchCreate,
) -> dict:
    q = await session.get(WorkQueue, data.queue_id)
    if not q:
        raise QueueNotFound()
    count = 0
    for item_data in data.items:
        item = WorkQueueItem(queue_id=data.queue_id, **item_data.model_dump())
        session.add(item)
        count += 1
    q.total_items = (q.total_items or 0) + count
    q.pending_items = (q.pending_items or 0) + count
    session.add(q)
    await session.commit()
    return {"success": True, "count": count}


async def delete_item(session: AsyncSession, item_id: int) -> None:
    item = await session.get(WorkQueueItem, item_id)
    if not item:
        raise QueueItemNotFound()
    q = await session.get(WorkQueue, item.queue_id)
    await session.delete(item)
    if q:
        q.total_items = max(0, (q.total_items or 1) - 1)
        session.add(q)
    await session.commit()


async def claim_item(
    session: AsyncSession, item_id: int, data: WorkQueueItemClaim,
) -> dict:
    item = await session.get(WorkQueueItem, item_id)
    if not item:
        raise QueueItemNotFound()
    item.status = "processing"
    item.worker_id = data.worker_id
    item.worker_ip = data.worker_ip
    item.worker_hostname = data.worker_hostname
    item.start_time = now_in_app_timezone()
    session.add(item)
    await session.commit()
    return {"success": True}


async def complete_item(
    session: AsyncSession, item_id: int, data: WorkQueueItemComplete,
) -> dict:
    item = await session.get(WorkQueueItem, item_id)
    if not item:
        raise QueueItemNotFound()
    item.status = "processed"
    item.end_time = now_in_app_timezone()
    item.result_message = data.result_message
    session.add(item)
    await session.commit()
    return {"success": True}


async def fail_item(
    session: AsyncSession, item_id: int, data: WorkQueueItemFail,
) -> dict:
    item = await session.get(WorkQueueItem, item_id)
    if not item:
        raise QueueItemNotFound()
    item.status = "exception"
    item.end_time = now_in_app_timezone()
    item.error_message = data.error_message
    item.error_traceback = data.error_traceback
    session.add(item)
    await session.commit()
    return {"success": True}


async def hold_item(
    session: AsyncSession, item_id: int, data: WorkQueueItemHold,
) -> dict:
    item = await session.get(WorkQueueItem, item_id)
    if not item:
        raise QueueItemNotFound()
    item.status = "onhold"
    item.description = data.description
    session.add(item)
    await session.commit()
    return {"success": True}


async def reenqueue_item(
    session: AsyncSession, item_id: int, data: WorkQueueItemReenqueue,
) -> dict:
    item = await session.get(WorkQueueItem, item_id)
    if not item:
        raise QueueItemNotFound()
    item.status = "queued"
    item.retry_count += 1
    item.last_retry_time = now_in_app_timezone()
    item.start_time = None
    item.end_time = None
    item.worker_id = None
    item.error_message = None
    item.error_traceback = None
    if data.effective_time:
        item.effective_time = data.effective_time
    if data.expire_time:
        item.expire_time = data.expire_time
    if data.description:
        item.description = data.description
    session.add(item)
    await session.commit()
    return {"success": True}


async def pop_item(
    session: AsyncSession, data: WorkQueueItemClaim,
) -> WorkQueueItemPublic:
    now = now_in_app_timezone()
    result = await session.execute(
        select(WorkQueueItem).where(
            WorkQueueItem.status == "queued",
            WorkQueueItem.effective_time <= now,
        ).order_by(WorkQueueItem.priority.desc(), WorkQueueItem.created_at.asc())
    )
    item = result.scalars().first()
    if not item:
        raise QueueItemNotFound()
    q = await session.get(WorkQueue, item.queue_id)
    if q and q.is_paused:
        raise QueueItemAlreadyClaimed("队列已暂停")
    item.status = "processing"
    item.worker_id = data.worker_id
    item.worker_ip = data.worker_ip
    item.worker_hostname = data.worker_hostname
    item.start_time = now
    session.add(item)
    await session.commit()
    return item  # type: ignore[return-value]


# ── Queue CRUD ──────────────────────────────────────────────────────────

async def list_queues(session: AsyncSession) -> list[WorkQueuePublic]:
    result = await session.execute(
        select(WorkQueue).order_by(WorkQueue.created_at.desc())
    )
    return result.scalars().all()  # type: ignore[return-value]


async def get_queue(session: AsyncSession, queue_id: int) -> WorkQueuePublic:
    q = await session.get(WorkQueue, queue_id)
    if not q:
        raise QueueNotFound()
    return q  # type: ignore[return-value]


async def create_queue(
    session: AsyncSession,
    data: WorkQueueCreate,
    created_by_id: int,
) -> WorkQueuePublic:
    q = WorkQueue(**data.model_dump(), created_by_id=created_by_id)
    session.add(q)
    await session.commit()
    await session.refresh(q)
    return q  # type: ignore[return-value]


async def update_queue(
    session: AsyncSession,
    queue_id: int,
    data: WorkQueueUpdate,
) -> WorkQueuePublic:
    q = await session.get(WorkQueue, queue_id)
    if not q:
        raise QueueNotFound()
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(q, k, v)
    session.add(q)
    await session.commit()
    await session.refresh(q)
    return q  # type: ignore[return-value]


async def delete_queue(session: AsyncSession, queue_id: int) -> None:
    q = await session.get(WorkQueue, queue_id)
    if not q:
        raise QueueNotFound()
    await session.delete(q)
    await session.commit()


async def pause_queue(session: AsyncSession, queue_id: int) -> dict:
    q = await session.get(WorkQueue, queue_id)
    if not q:
        raise QueueNotFound()
    q.is_paused = True
    session.add(q)
    await session.commit()
    return {"success": True}


async def resume_queue(session: AsyncSession, queue_id: int) -> dict:
    q = await session.get(WorkQueue, queue_id)
    if not q:
        raise QueueNotFound()
    q.is_paused = False
    session.add(q)
    await session.commit()
    return {"success": True}


async def clear_queue(session: AsyncSession, queue_id: int) -> dict:
    q = await session.get(WorkQueue, queue_id)
    if not q:
        raise QueueNotFound()
    result = await session.execute(
        select(WorkQueueItem).where(WorkQueueItem.queue_id == queue_id)
    )
    for item in result.scalars().all():
        await session.delete(item)
    q.total_items = 0
    q.pending_items = 0
    q.processing_items = 0
    q.completed_items = 0
    q.failed_items = 0
    session.add(q)
    await session.commit()
    return {"success": True}
