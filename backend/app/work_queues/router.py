from fastapi import APIRouter, HTTPException, Query

from app.api.deps import AsyncSessionDep, CurrentUserAsync
from app.work_queues import service
from app.work_queues.exceptions import (
    QueueItemNotFound, QueueNotFound, QueueItemAlreadyClaimed,
)
from app.work_queues.schemas import (
    WorkQueuePublic, WorkQueueCreate, WorkQueueUpdate,
    WorkQueueItemPublic, WorkQueueItemCreate,
    WorkQueueItemBatchCreate, WorkQueueItemClaim, WorkQueueItemComplete,
    WorkQueueItemFail, WorkQueueItemHold, WorkQueueItemReenqueue,
)

router = APIRouter(prefix="/work-queues", tags=["work-queues"])


# ── Queue items ────────────────────────────────────────────────────────

@router.get("/items", response_model=list[WorkQueueItemPublic])
async def list_items(
    session: AsyncSessionDep,
    queue_id: int | None = None,
    status: str | None = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    return await service.list_items(session, queue_id, status, skip, limit)


@router.post("/items", response_model=WorkQueueItemPublic, status_code=201)
async def create_item(data: WorkQueueItemCreate, session: AsyncSessionDep):
    try:
        return await service.create_item(session, data)
    except QueueNotFound:
        raise HTTPException(status_code=404, detail="队列不存在")


@router.post("/items/batch_create", response_model=dict)
async def batch_create_items(
    data: WorkQueueItemBatchCreate, session: AsyncSessionDep,
):
    try:
        return await service.batch_create_items(session, data)
    except QueueNotFound:
        raise HTTPException(status_code=404, detail="队列不存在")


@router.delete("/items/{item_id}", status_code=204)
async def delete_item(item_id: int, session: AsyncSessionDep):
    try:
        await service.delete_item(session, item_id)
    except QueueItemNotFound:
        raise HTTPException(status_code=404)


@router.post("/items/{item_id}/claim")
async def claim_item(item_id: int, data: WorkQueueItemClaim, session: AsyncSessionDep):
    try:
        return await service.claim_item(session, item_id, data)
    except QueueItemNotFound:
        raise HTTPException(status_code=404)


@router.post("/items/{item_id}/complete")
async def complete_item(
    item_id: int, data: WorkQueueItemComplete, session: AsyncSessionDep,
):
    try:
        return await service.complete_item(session, item_id, data)
    except QueueItemNotFound:
        raise HTTPException(status_code=404)


@router.post("/items/{item_id}/fail")
async def fail_item(item_id: int, data: WorkQueueItemFail, session: AsyncSessionDep):
    try:
        return await service.fail_item(session, item_id, data)
    except QueueItemNotFound:
        raise HTTPException(status_code=404)


@router.post("/items/{item_id}/hold")
async def hold_item(item_id: int, data: WorkQueueItemHold, session: AsyncSessionDep):
    try:
        return await service.hold_item(session, item_id, data)
    except QueueItemNotFound:
        raise HTTPException(status_code=404)


@router.patch("/items/{item_id}/reenqueue")
async def reenqueue_item(
    item_id: int, data: WorkQueueItemReenqueue, session: AsyncSessionDep,
):
    try:
        return await service.reenqueue_item(session, item_id, data)
    except QueueItemNotFound:
        raise HTTPException(status_code=404)


@router.post("/items/pop", response_model=WorkQueueItemPublic)
async def pop_item(data: WorkQueueItemClaim, session: AsyncSessionDep):
    try:
        return await service.pop_item(session, data)
    except QueueItemNotFound:
        raise HTTPException(status_code=404, detail="无可用的队列项")
    except QueueItemAlreadyClaimed as e:
        raise HTTPException(status_code=400, detail=str(e))


# ── Queue CRUD ──────────────────────────────────────────────────────────

@router.get("", response_model=list[WorkQueuePublic])
async def list_queues(session: AsyncSessionDep):
    return await service.list_queues(session)


@router.get("/{queue_id}", response_model=WorkQueuePublic)
async def get_queue(queue_id: int, session: AsyncSessionDep):
    try:
        return await service.get_queue(session, queue_id)
    except QueueNotFound:
        raise HTTPException(status_code=404, detail="队列不存在")


@router.post("", response_model=WorkQueuePublic, status_code=201)
async def create_queue(
    data: WorkQueueCreate, session: AsyncSessionDep, current_user: CurrentUserAsync,
):
    return await service.create_queue(session, data, current_user.id)


@router.patch("/{queue_id}", response_model=WorkQueuePublic)
async def update_queue(queue_id: int, data: WorkQueueUpdate, session: AsyncSessionDep):
    try:
        return await service.update_queue(session, queue_id, data)
    except QueueNotFound:
        raise HTTPException(status_code=404, detail="队列不存在")


@router.delete("/{queue_id}", status_code=204)
async def delete_queue(queue_id: int, session: AsyncSessionDep):
    try:
        await service.delete_queue(session, queue_id)
    except QueueNotFound:
        raise HTTPException(status_code=404, detail="队列不存在")


@router.post("/{queue_id}/pause")
async def pause_queue(queue_id: int, session: AsyncSessionDep):
    try:
        return await service.pause_queue(session, queue_id)
    except QueueNotFound:
        raise HTTPException(status_code=404)


@router.post("/{queue_id}/resume")
async def resume_queue(queue_id: int, session: AsyncSessionDep):
    try:
        return await service.resume_queue(session, queue_id)
    except QueueNotFound:
        raise HTTPException(status_code=404)


@router.post("/{queue_id}/clear")
async def clear_queue(queue_id: int, session: AsyncSessionDep):
    try:
        return await service.clear_queue(session, queue_id)
    except QueueNotFound:
        raise HTTPException(status_code=404)
