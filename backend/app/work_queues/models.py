from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import DateTime, Column, Text, JSON
from sqlmodel import Field, Relationship, SQLModel
from app.core.time import now_in_app_timezone

if TYPE_CHECKING:
    from app.auth.models import User


def utcnow() -> datetime:
    return now_in_app_timezone()


class WorkQueueBase(SQLModel):
    name: str = Field(unique=True, max_length=200)
    description: str | None = Field(default=None, sa_column=Column(Text))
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


class WorkQueue(WorkQueueBase, table=True):
    __tablename__ = "xbot_work_queue"

    id: int = Field(default=None, primary_key=True)
    created_by_id: int | None = Field(default=None, foreign_key="xbot_user.id", ondelete="SET NULL")
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"onupdate": utcnow},
    )

    created_by_user: Optional["User"] = Relationship(back_populates="work_queues")
    items: list["WorkQueueItem"] = Relationship(back_populates="queue")


class WorkQueueItemBase(SQLModel):
    name: str = Field(max_length=500)
    priority: int = 2
    business_data: dict = Field(default_factory=dict, sa_column=Column(JSON))
    status: str = Field(default="queued", max_length=20)
    effective_time: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    expire_time: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    worker_id: str | None = Field(default=None, max_length=100)
    worker_ip: str | None = Field(default=None, max_length=50)
    worker_hostname: str | None = Field(default=None, max_length=255)
    start_time: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    end_time: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    retry_count: int = 0
    max_retry_times: int = 3
    last_retry_time: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    result_message: str | None = Field(default=None, sa_column=Column(Text))
    error_message: str | None = Field(default=None, sa_column=Column(Text))
    error_traceback: str | None = Field(default=None, sa_column=Column(Text))
    description: str | None = Field(default=None, sa_column=Column(Text))
    extra_data: dict = Field(default_factory=dict, sa_column=Column(JSON))


class WorkQueueItem(WorkQueueItemBase, table=True):
    __tablename__ = "xbot_work_queue_item"

    id: int = Field(default=None, primary_key=True)
    queue_id: int = Field(foreign_key="xbot_work_queue.id", ondelete="CASCADE")
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"onupdate": utcnow},
    )

    queue: WorkQueue = Relationship(back_populates="items")
