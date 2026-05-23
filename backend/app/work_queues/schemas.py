from datetime import datetime

from sqlmodel import SQLModel

from app.core.base import CustomModel


class WorkQueuePublic(CustomModel):
    id: int
    name: str
    description: str | None = None
    max_retry_times: int = 3
    timeout_seconds: int = 3600
    max_concurrent: int = 1
    is_active: bool = True
    is_paused: bool = False
    total_items: int = 0
    pending_items: int = 0
    processing_items: int = 0
    completed_items: int = 0
    failed_items: int = 0
    created_at: datetime | None = None
    updated_at: datetime | None = None


class WorkQueuesPublic(SQLModel):
    data: list[WorkQueuePublic]
    count: int


class WorkQueueCreate(SQLModel):
    name: str
    description: str | None = None
    max_retry_times: int = 3
    timeout_seconds: int = 3600
    max_concurrent: int = 1


class WorkQueueUpdate(SQLModel):
    name: str | None = None
    description: str | None = None
    max_retry_times: int | None = None
    timeout_seconds: int | None = None
    max_concurrent: int | None = None


class WorkQueueItemPublic(CustomModel):
    id: int
    queue_id: int
    name: str
    priority: int = 2
    business_data: dict = {}
    status: str = "queued"
    effective_time: datetime | None = None
    expire_time: datetime | None = None
    worker_id: str | None = None
    worker_ip: str | None = None
    worker_hostname: str | None = None
    start_time: datetime | None = None
    end_time: datetime | None = None
    retry_count: int = 0
    max_retry_times: int = 3
    last_retry_time: datetime | None = None
    result_message: str | None = None
    error_message: str | None = None
    error_traceback: str | None = None
    description: str | None = None
    extra_data: dict = {}
    created_at: datetime | None = None
    updated_at: datetime | None = None


class WorkQueueItemsPublic(SQLModel):
    data: list[WorkQueueItemPublic]
    count: int


class WorkQueueItemCreate(SQLModel):
    queue_id: int
    name: str
    priority: int = 2
    business_data: dict = {}
    effective_time: datetime | None = None
    expire_time: datetime | None = None
    description: str | None = None
    extra_data: dict = {}


class WorkQueueItemBatchCreate(SQLModel):
    queue_id: int
    items: list[WorkQueueItemCreate]


class WorkQueueItemBatchCreateResponse(SQLModel):
    success: bool = True
    count: int


class WorkQueueItemClaim(SQLModel):
    worker_id: str
    worker_ip: str | None = None
    worker_hostname: str | None = None


class WorkQueueActionResponse(SQLModel):
    success: bool = True


class WorkQueueItemComplete(SQLModel):
    result_message: str = ""


class WorkQueueItemFail(SQLModel):
    error_message: str = ""
    error_traceback: str = ""


class WorkQueueItemHold(SQLModel):
    description: str = ""


class WorkQueueItemReenqueue(SQLModel):
    effective_time: datetime | None = None
    expire_time: datetime | None = None
    description: str = ""
