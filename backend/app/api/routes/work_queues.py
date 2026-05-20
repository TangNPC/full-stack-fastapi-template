from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, Query
from sqlmodel import select, func

from app.api.deps import SessionDep, CurrentUser
from app.models import (
    WorkQueue, WorkQueuePublic, WorkQueueCreate, WorkQueueUpdate,
    WorkQueueItem, WorkQueueItemPublic, WorkQueueItemCreate,
    WorkQueueItemBatchCreate, WorkQueueItemClaim, WorkQueueItemComplete,
    WorkQueueItemFail, WorkQueueItemHold, WorkQueueItemReenqueue,
)

router = APIRouter(prefix="/work-queues", tags=["work-queues"])


# ---- Queue Items (must be before /{queue_id} to avoid route conflict) ----
@router.get("/items", response_model=list[WorkQueueItemPublic])
def list_items(
    session: SessionDep,
    queue_id: int | None = None,
    status: str | None = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    query = select(WorkQueueItem)
    if queue_id:
        query = query.where(WorkQueueItem.queue_id == queue_id)
    if status:
        query = query.where(WorkQueueItem.status == status)
    query = query.order_by(WorkQueueItem.priority.desc(), WorkQueueItem.created_at.desc())
    return session.exec(query.offset(skip).limit(limit)).all()


@router.post("/items", response_model=WorkQueueItemPublic, status_code=201)
def create_item(data: WorkQueueItemCreate, session: SessionDep):
    q = session.get(WorkQueue, data.queue_id)
    if not q:
        raise HTTPException(status_code=404, detail="队列不存在")
    item = WorkQueueItem(**data.model_dump())
    session.add(item)
    q.total_items = (q.total_items or 0) + 1
    q.pending_items = (q.pending_items or 0) + 1
    session.add(q)
    session.commit()
    session.refresh(item)
    return item


@router.post("/items/batch_create", response_model=dict)
def batch_create_items(data: WorkQueueItemBatchCreate, session: SessionDep):
    q = session.get(WorkQueue, data.queue_id)
    if not q:
        raise HTTPException(status_code=404, detail="队列不存在")
    count = 0
    for item_data in data.items:
        item = WorkQueueItem(queue_id=data.queue_id, **item_data.model_dump())
        session.add(item)
        count += 1
    q.total_items = (q.total_items or 0) + count
    q.pending_items = (q.pending_items or 0) + count
    session.add(q)
    session.commit()
    return {"success": True, "count": count}


@router.delete("/items/{item_id}", status_code=204)
def delete_item(item_id: int, session: SessionDep):
    item = session.get(WorkQueueItem, item_id)
    if not item:
        raise HTTPException(status_code=404)
    q = session.get(WorkQueue, item.queue_id)
    session.delete(item)
    if q:
        q.total_items = max(0, (q.total_items or 1) - 1)
        session.add(q)
    session.commit()


@router.post("/items/{item_id}/claim")
def claim_item(item_id: int, data: WorkQueueItemClaim, session: SessionDep):
    item = session.get(WorkQueueItem, item_id)
    if not item:
        raise HTTPException(status_code=404)
    item.status = "processing"
    item.worker_id = data.worker_id
    item.worker_ip = data.worker_ip
    item.worker_hostname = data.worker_hostname
    item.start_time = datetime.now(timezone.utc)
    session.add(item)
    session.commit()
    return {"success": True}


@router.post("/items/{item_id}/complete")
def complete_item(item_id: int, data: WorkQueueItemComplete, session: SessionDep):
    item = session.get(WorkQueueItem, item_id)
    if not item:
        raise HTTPException(status_code=404)
    item.status = "processed"
    item.end_time = datetime.now(timezone.utc)
    item.result_message = data.result_message
    session.add(item)
    session.commit()
    return {"success": True}


@router.post("/items/{item_id}/fail")
def fail_item(item_id: int, data: WorkQueueItemFail, session: SessionDep):
    item = session.get(WorkQueueItem, item_id)
    if not item:
        raise HTTPException(status_code=404)
    item.status = "exception"
    item.end_time = datetime.now(timezone.utc)
    item.error_message = data.error_message
    item.error_traceback = data.error_traceback
    session.add(item)
    session.commit()
    return {"success": True}


@router.post("/items/{item_id}/hold")
def hold_item(item_id: int, data: WorkQueueItemHold, session: SessionDep):
    item = session.get(WorkQueueItem, item_id)
    if not item:
        raise HTTPException(status_code=404)
    item.status = "onhold"
    item.description = data.description
    session.add(item)
    session.commit()
    return {"success": True}


@router.patch("/items/{item_id}/reenqueue")
def reenqueue_item(item_id: int, data: WorkQueueItemReenqueue, session: SessionDep):
    item = session.get(WorkQueueItem, item_id)
    if not item:
        raise HTTPException(status_code=404)
    item.status = "queued"
    item.retry_count += 1
    item.last_retry_time = datetime.now(timezone.utc)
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
    session.commit()
    return {"success": True}


@router.post("/items/pop")
def pop_item(data: WorkQueueItemClaim, session: SessionDep):
    """Pop the next available item from any active queue."""
    now = datetime.now(timezone.utc)
    item = session.exec(
        select(WorkQueueItem).where(
            WorkQueueItem.status == "queued",
            WorkQueueItem.effective_time <= now,
        ).order_by(WorkQueueItem.priority.desc(), WorkQueueItem.created_at.asc())
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail="无可用的队列项")
    # check queue is not paused
    q = session.get(WorkQueue, item.queue_id)
    if q and q.is_paused:
        raise HTTPException(status_code=400, detail="队列已暂停")
    item.status = "processing"
    item.worker_id = data.worker_id
    item.worker_ip = data.worker_ip
    item.worker_hostname = data.worker_hostname
    item.start_time = now
    session.add(item)
    session.commit()
    return item


# ---- Queue CRUD (after /items to avoid route conflict with /{queue_id}) ----
@router.get("", response_model=list[WorkQueuePublic])
def list_queues(session: SessionDep):
    queues = session.exec(select(WorkQueue).order_by(WorkQueue.created_at.desc())).all()
    return queues


@router.get("/{queue_id}", response_model=WorkQueuePublic)
def get_queue(queue_id: int, session: SessionDep):
    q = session.get(WorkQueue, queue_id)
    if not q:
        raise HTTPException(status_code=404, detail="队列不存在")
    return q


@router.post("", response_model=WorkQueuePublic, status_code=201)
def create_queue(data: WorkQueueCreate, session: SessionDep, current_user: CurrentUser):
    q = WorkQueue(**data.model_dump(), created_by_id=current_user.id)
    session.add(q)
    session.commit()
    session.refresh(q)
    return q


@router.patch("/{queue_id}", response_model=WorkQueuePublic)
def update_queue(queue_id: int, data: WorkQueueUpdate, session: SessionDep):
    q = session.get(WorkQueue, queue_id)
    if not q:
        raise HTTPException(status_code=404, detail="队列不存在")
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(q, k, v)
    session.add(q)
    session.commit()
    session.refresh(q)
    return q


@router.delete("/{queue_id}", status_code=204)
def delete_queue(queue_id: int, session: SessionDep):
    q = session.get(WorkQueue, queue_id)
    if not q:
        raise HTTPException(status_code=404, detail="队列不存在")
    session.delete(q)
    session.commit()


@router.post("/{queue_id}/pause")
def pause_queue(queue_id: int, session: SessionDep):
    q = session.get(WorkQueue, queue_id)
    if not q:
        raise HTTPException(status_code=404)
    q.is_paused = True
    session.add(q)
    session.commit()
    return {"success": True}


@router.post("/{queue_id}/resume")
def resume_queue(queue_id: int, session: SessionDep):
    q = session.get(WorkQueue, queue_id)
    if not q:
        raise HTTPException(status_code=404)
    q.is_paused = False
    session.add(q)
    session.commit()
    return {"success": True}


@router.post("/{queue_id}/clear")
def clear_queue(queue_id: int, session: SessionDep):
    q = session.get(WorkQueue, queue_id)
    if not q:
        raise HTTPException(status_code=404)
    items = session.exec(select(WorkQueueItem).where(WorkQueueItem.queue_id == queue_id)).all()
    for item in items:
        session.delete(item)
    q.total_items = 0
    q.pending_items = 0
    q.processing_items = 0
    q.completed_items = 0
    q.failed_items = 0
    session.add(q)
    session.commit()
    return {"success": True}