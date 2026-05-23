from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import func, select

from app.core.time import ensure_app_timezone, now_in_app_timezone
from app.work_queues.exceptions import (
    QueueConcurrencyLimitReached,
    QueueItemAlreadyClaimed,
    QueueItemInvalidState,
    QueueItemNotFound,
    QueueItemRetryLimitExceeded,
    QueueNotFound,
    QueuePaused,
)
from app.work_queues.models import WorkQueue, WorkQueueItem
from app.work_queues.schemas import (
    WorkQueueCreate,
    WorkQueueItemBatchCreate,
    WorkQueueItemClaim,
    WorkQueueItemComplete,
    WorkQueueItemCreate,
    WorkQueueItemFail,
    WorkQueueItemHold,
    WorkQueueItemPublic,
    WorkQueueItemReenqueue,
    WorkQueuePublic,
    WorkQueueUpdate,
)


def _seconds_since(start_time, now) -> float:
    normalized_start = ensure_app_timezone(start_time)
    normalized_now = ensure_app_timezone(now)
    if normalized_start is None or normalized_now is None:
        return 0
    return (normalized_now - normalized_start).total_seconds()


async def _mark_timed_out_processing_items(session: AsyncSession) -> set[int]:
    now = now_in_app_timezone()
    rows = await session.execute(
        select(WorkQueueItem, WorkQueue)
        .join(WorkQueue, WorkQueue.id == WorkQueueItem.queue_id)
        .where(
            WorkQueueItem.status == "processing",
            WorkQueueItem.start_time.is_not(None),
        )
    )
    touched_queue_ids: set[int] = set()
    for item, queue in rows.all():
        if not item.start_time:
            continue
        timeout_seconds = max(0, queue.timeout_seconds or 0)
        if timeout_seconds == 0:
            continue
        elapsed = _seconds_since(item.start_time, now)
        if elapsed < timeout_seconds:
            continue
        item.status = "exception"
        item.end_time = now
        if not item.error_message:
            item.error_message = "任务处理超时"
        session.add(item)
        touched_queue_ids.add(item.queue_id)
    return touched_queue_ids


async def _mark_expired_queued_items(session: AsyncSession) -> set[int]:
    now = now_in_app_timezone()
    touched_queue_ids: set[int] = set()
    rows = await session.execute(
        select(WorkQueueItem).where(
            WorkQueueItem.status == "queued",
            WorkQueueItem.expire_time.is_not(None),
        )
    )
    items = rows.scalars().all() if hasattr(rows, "scalars") else rows.all()
    for item in items:
        expire_time = ensure_app_timezone(item.expire_time)
        if expire_time is None or expire_time >= now:
            continue
        item.status = "expired"
        item.end_time = now
        if not item.error_message:
            item.error_message = "任务已过期"
        session.add(item)
        touched_queue_ids.add(item.queue_id)
    return touched_queue_ids


async def _reconcile_runtime_statuses(session: AsyncSession) -> set[int]:
    touched_queue_ids = set()
    touched_queue_ids.update(await _mark_expired_queued_items(session))
    touched_queue_ids.update(await _mark_timed_out_processing_items(session))
    return touched_queue_ids


async def _get_queue_or_raise(session: AsyncSession, queue_id: int) -> WorkQueue:
    queue = await session.get(WorkQueue, queue_id)
    if not queue:
        raise QueueNotFound()
    return queue


async def _get_item_or_raise(session: AsyncSession, item_id: int) -> WorkQueueItem:
    item = await session.get(WorkQueueItem, item_id)
    if not item:
        raise QueueItemNotFound()
    return item


async def _refresh_queue_counters(session: AsyncSession, queue_id: int) -> WorkQueue:
    queue = await _get_queue_or_raise(session, queue_id)
    rows = await session.execute(
        select(WorkQueueItem.status, func.count())
        .where(WorkQueueItem.queue_id == queue_id)
        .group_by(WorkQueueItem.status)
    )
    counts = {status: count for status, count in rows.all()}

    queue.pending_items = counts.get("queued", 0)
    queue.processing_items = counts.get("processing", 0)
    queue.completed_items = counts.get("processed", 0)
    queue.failed_items = counts.get("exception", 0)
    queue.total_items = sum(counts.values())
    session.add(queue)
    return queue


def _ensure_queue_accepts_work(queue: WorkQueue) -> None:
    if not queue.is_active:
        raise QueuePaused("队列已停用")
    if queue.is_paused:
        raise QueuePaused("队列已暂停")


def _ensure_item_status(item: WorkQueueItem, expected: set[str], action: str) -> None:
    if item.status not in expected:
        expected_label = " / ".join(sorted(expected))
        raise QueueItemInvalidState(
            f"队列项当前状态为 {item.status}，不能执行{action}，期望状态: {expected_label}"
        )


def _normalize_item_payload(
    data: WorkQueueItemCreate,
    queue: WorkQueue,
) -> dict:
    payload = data.model_dump()
    payload["max_retry_times"] = queue.max_retry_times
    return payload


# ── Queue items ────────────────────────────────────────────────────────

async def list_items(
    session: AsyncSession,
    queue_id: int | None = None,
    status: str | None = None,
    skip: int = 0,
    limit: int = 100,
) -> list[WorkQueueItemPublic]:
    touched_queue_ids = await _reconcile_runtime_statuses(session)
    for queue_id_to_refresh in touched_queue_ids:
        await _refresh_queue_counters(session, queue_id_to_refresh)
    if touched_queue_ids:
        await session.commit()

    query = select(WorkQueueItem)
    if queue_id:
        query = query.where(WorkQueueItem.queue_id == queue_id)
    if status:
        query = query.where(WorkQueueItem.status == status)
    query = query.order_by(
        WorkQueueItem.priority.desc(),
        WorkQueueItem.created_at.desc(),
    )
    result = await session.execute(query.offset(skip).limit(limit))
    items = result.scalars().all() if hasattr(result, "scalars") else result.all()
    return items  # type: ignore[return-value]


async def create_item(
    session: AsyncSession, data: WorkQueueItemCreate,
) -> WorkQueueItemPublic:
    queue = await _get_queue_or_raise(session, data.queue_id)
    item = WorkQueueItem(**_normalize_item_payload(data, queue))
    session.add(item)
    await session.flush()
    await _refresh_queue_counters(session, queue.id)
    await session.commit()
    await session.refresh(item)
    return item  # type: ignore[return-value]


async def batch_create_items(
    session: AsyncSession, data: WorkQueueItemBatchCreate,
) -> dict:
    queue = await _get_queue_or_raise(session, data.queue_id)
    count = 0
    for raw_item in data.items:
        payload = _normalize_item_payload(raw_item, queue)
        payload["queue_id"] = data.queue_id
        session.add(WorkQueueItem(**payload))
        count += 1
    await session.flush()
    await _refresh_queue_counters(session, queue.id)
    await session.commit()
    return {"success": True, "count": count}


async def delete_item(session: AsyncSession, item_id: int) -> None:
    item = await _get_item_or_raise(session, item_id)
    queue_id = item.queue_id
    await session.delete(item)
    await session.flush()
    await _refresh_queue_counters(session, queue_id)
    await session.commit()


async def claim_item(
    session: AsyncSession, item_id: int, data: WorkQueueItemClaim,
) -> dict:
    item = await _get_item_or_raise(session, item_id)
    queue = await _get_queue_or_raise(session, item.queue_id)
    _ensure_queue_accepts_work(queue)
    _ensure_item_status(item, {"queued"}, "认领")
    if queue.max_concurrent > 0 and (queue.processing_items or 0) >= queue.max_concurrent:
        raise QueueConcurrencyLimitReached("队列已达到最大并发数")

    item.status = "processing"
    item.worker_id = data.worker_id
    item.worker_ip = data.worker_ip
    item.worker_hostname = data.worker_hostname
    item.start_time = now_in_app_timezone()
    item.end_time = None
    session.add(item)
    await session.flush()
    await _refresh_queue_counters(session, queue.id)
    await session.commit()
    return {"success": True}


async def complete_item(
    session: AsyncSession, item_id: int, data: WorkQueueItemComplete,
) -> dict:
    item = await _get_item_or_raise(session, item_id)
    _ensure_item_status(item, {"processing"}, "完成")
    item.status = "processed"
    item.end_time = now_in_app_timezone()
    item.result_message = data.result_message
    session.add(item)
    await session.flush()
    await _refresh_queue_counters(session, item.queue_id)
    await session.commit()
    return {"success": True}


async def fail_item(
    session: AsyncSession, item_id: int, data: WorkQueueItemFail,
) -> dict:
    item = await _get_item_or_raise(session, item_id)
    _ensure_item_status(item, {"processing"}, "失败")
    item.status = "exception"
    item.end_time = now_in_app_timezone()
    item.error_message = data.error_message
    item.error_traceback = data.error_traceback
    session.add(item)
    await session.flush()
    await _refresh_queue_counters(session, item.queue_id)
    await session.commit()
    return {"success": True}


async def hold_item(
    session: AsyncSession, item_id: int, data: WorkQueueItemHold,
) -> dict:
    item = await _get_item_or_raise(session, item_id)
    _ensure_item_status(item, {"processing"}, "挂起")
    item.status = "onhold"
    item.description = data.description
    item.end_time = None
    session.add(item)
    await session.flush()
    await _refresh_queue_counters(session, item.queue_id)
    await session.commit()
    return {"success": True}


async def reenqueue_item(
    session: AsyncSession, item_id: int, data: WorkQueueItemReenqueue,
) -> dict:
    item = await _get_item_or_raise(session, item_id)
    queue = await _get_queue_or_raise(session, item.queue_id)
    _ensure_item_status(item, {"exception", "onhold"}, "重新入队")
    if item.retry_count >= item.max_retry_times:
        raise QueueItemRetryLimitExceeded("队列项已达到最大重试次数")
    _ensure_queue_accepts_work(queue)

    item.status = "queued"
    item.retry_count += 1
    item.last_retry_time = now_in_app_timezone()
    item.start_time = None
    item.end_time = None
    item.worker_id = None
    item.worker_ip = None
    item.worker_hostname = None
    item.result_message = None
    item.error_message = None
    item.error_traceback = None
    if data.effective_time:
        item.effective_time = data.effective_time
    if data.expire_time:
        item.expire_time = data.expire_time
    if data.description:
        item.description = data.description
    session.add(item)
    await session.flush()
    await _refresh_queue_counters(session, queue.id)
    await session.commit()
    return {"success": True}


async def pop_item(
    session: AsyncSession, data: WorkQueueItemClaim,
) -> WorkQueueItemPublic:
    now = now_in_app_timezone()
    touched_queue_ids = await _reconcile_runtime_statuses(session)

    result = await session.execute(
        select(WorkQueueItem, WorkQueue)
        .join(WorkQueue, WorkQueue.id == WorkQueueItem.queue_id)
        .where(
            WorkQueueItem.status == "queued",
            WorkQueue.is_active == True,
            WorkQueue.is_paused == False,
        )
        .order_by(WorkQueueItem.priority.desc(), WorkQueueItem.created_at.asc())
    )

    selected_item: WorkQueueItem | None = None
    selected_queue: WorkQueue | None = None

    for item, queue in result.all():
        effective_time = ensure_app_timezone(item.effective_time)
        expire_time = ensure_app_timezone(item.expire_time)
        if effective_time and effective_time > now:
            continue
        if expire_time and expire_time < now:
            continue
        if queue.max_concurrent > 0 and (queue.processing_items or 0) >= queue.max_concurrent:
            continue
        selected_item = item
        selected_queue = queue
        break

    for queue_id in touched_queue_ids:
        await _refresh_queue_counters(session, queue_id)

    if not selected_item or not selected_queue:
        if touched_queue_ids:
            await session.commit()
        raise QueueItemNotFound()

    if selected_item.status != "queued":
        raise QueueItemAlreadyClaimed("队列项已被其他 worker 认领")

    selected_item.status = "processing"
    selected_item.worker_id = data.worker_id
    selected_item.worker_ip = data.worker_ip
    selected_item.worker_hostname = data.worker_hostname
    selected_item.start_time = now
    selected_item.end_time = None
    session.add(selected_item)
    await session.flush()
    await _refresh_queue_counters(session, selected_queue.id)
    await session.commit()
    await session.refresh(selected_item)
    return selected_item  # type: ignore[return-value]


# ── Queue CRUD ──────────────────────────────────────────────────────────

async def list_queues(session: AsyncSession) -> list[WorkQueuePublic]:
    touched_queue_ids = await _reconcile_runtime_statuses(session)
    result = await session.execute(
        select(WorkQueue).order_by(WorkQueue.created_at.desc())
    )
    queues = result.scalars().all()
    for queue in queues:
        await _refresh_queue_counters(session, queue.id)
    if queues or touched_queue_ids:
        await session.commit()
    return queues  # type: ignore[return-value]


async def get_queue(session: AsyncSession, queue_id: int) -> WorkQueuePublic:
    touched_queue_ids = await _reconcile_runtime_statuses(session)
    queue = await _refresh_queue_counters(session, queue_id)
    if touched_queue_ids or queue:
        await session.commit()
    return queue  # type: ignore[return-value]


async def create_queue(
    session: AsyncSession,
    data: WorkQueueCreate,
    created_by_id: int,
) -> WorkQueuePublic:
    queue = WorkQueue(**data.model_dump(), created_by_id=created_by_id)
    session.add(queue)
    await session.commit()
    await session.refresh(queue)
    return queue  # type: ignore[return-value]


async def update_queue(
    session: AsyncSession,
    queue_id: int,
    data: WorkQueueUpdate,
) -> WorkQueuePublic:
    queue = await _get_queue_or_raise(session, queue_id)
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(queue, key, value)
    session.add(queue)
    await session.flush()
    await _refresh_queue_counters(session, queue.id)
    await session.commit()
    await session.refresh(queue)
    return queue  # type: ignore[return-value]


async def delete_queue(session: AsyncSession, queue_id: int) -> None:
    queue = await _get_queue_or_raise(session, queue_id)
    await session.delete(queue)
    await session.commit()


async def pause_queue(session: AsyncSession, queue_id: int) -> dict:
    queue = await _get_queue_or_raise(session, queue_id)
    queue.is_paused = True
    session.add(queue)
    await session.commit()
    return {"success": True}


async def resume_queue(session: AsyncSession, queue_id: int) -> dict:
    queue = await _get_queue_or_raise(session, queue_id)
    queue.is_paused = False
    session.add(queue)
    await session.commit()
    return {"success": True}


async def clear_queue(session: AsyncSession, queue_id: int) -> dict:
    queue = await _get_queue_or_raise(session, queue_id)
    result = await session.execute(
        select(WorkQueueItem).where(WorkQueueItem.queue_id == queue_id)
    )
    for item in result.scalars().all():
        await session.delete(item)
    await session.flush()
    await _refresh_queue_counters(session, queue.id)
    await session.commit()
    return {"success": True}
