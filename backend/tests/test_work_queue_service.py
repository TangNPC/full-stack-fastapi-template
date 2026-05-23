import asyncio
from datetime import timedelta
from zoneinfo import ZoneInfo

from sqlmodel import Session, delete

from app.core.db import engine, init_db
from app.work_queues import service
from app.work_queues.exceptions import (
    QueueConcurrencyLimitReached,
    QueueItemInvalidState,
    QueueItemRetryLimitExceeded,
)
from app.work_queues.models import WorkQueue, WorkQueueItem
from app.work_queues.schemas import (
    WorkQueueCreate,
    WorkQueueItemClaim,
    WorkQueueItemComplete,
    WorkQueueItemCreate,
    WorkQueueItemFail,
    WorkQueueItemReenqueue,
)
from app.core.time import now_in_app_timezone


class AsyncSessionAdapter:
    def __init__(self, session: Session):
        self._session = session

    def add(self, instance):
        self._session.add(instance)

    async def execute(self, statement):
        return self._session.exec(statement)

    async def get(self, model, identity):
        return self._session.get(model, identity)

    async def commit(self):
        self._session.commit()

    async def refresh(self, instance):
        self._session.refresh(instance)

    async def delete(self, instance):
        self._session.delete(instance)

    async def flush(self):
        self._session.flush()


def run(coro):
    return asyncio.run(coro)


def setup_function() -> None:
    with Session(engine) as session:
        init_db(session)
        session.execute(delete(WorkQueueItem))
        session.execute(delete(WorkQueue))
        session.commit()


def teardown_function() -> None:
    with Session(engine) as session:
        session.execute(delete(WorkQueueItem))
        session.execute(delete(WorkQueue))
        session.commit()


def create_queue(name: str, max_retry_times: int = 2, max_concurrent: int = 1):
    with Session(engine) as session:
        async_session = AsyncSessionAdapter(session)
        return run(
            service.create_queue(
                async_session,
                WorkQueueCreate(
                    name=name,
                    description="test",
                    max_retry_times=max_retry_times,
                    timeout_seconds=120,
                    max_concurrent=max_concurrent,
                ),
                created_by_id=1,
            )
        )


def create_item(queue_id: int, name: str, priority: int = 5):
    with Session(engine) as session:
        async_session = AsyncSessionAdapter(session)
        return run(
            service.create_item(
                async_session,
                WorkQueueItemCreate(
                    queue_id=queue_id,
                    name=name,
                    priority=priority,
                    business_data={"kind": "demo"},
                ),
            )
        )


def test_work_queue_counters_follow_item_lifecycle() -> None:
    queue = create_queue("生命周期队列")
    item = create_item(queue.id, "任务A")

    with Session(engine) as session:
        async_session = AsyncSessionAdapter(session)
        queue = run(service.get_queue(async_session, queue.id))
        assert queue.total_items == 1
        assert queue.pending_items == 1
        assert queue.processing_items == 0

    with Session(engine) as session:
        async_session = AsyncSessionAdapter(session)
        run(
            service.claim_item(
                async_session,
                item.id,
                WorkQueueItemClaim(worker_id="tester-ui"),
            )
        )

    with Session(engine) as session:
        async_session = AsyncSessionAdapter(session)
        queue = run(service.get_queue(async_session, queue.id))
        assert queue.pending_items == 0
        assert queue.processing_items == 1

    with Session(engine) as session:
        async_session = AsyncSessionAdapter(session)
        run(
            service.complete_item(
                async_session,
                item.id,
                WorkQueueItemComplete(result_message="ok"),
            )
        )

    with Session(engine) as session:
        async_session = AsyncSessionAdapter(session)
        queue = run(service.get_queue(async_session, queue.id))
        assert queue.processing_items == 0
        assert queue.completed_items == 1


def test_work_queue_rejects_invalid_state_transition() -> None:
    queue = create_queue("状态校验队列")
    item = create_item(queue.id, "任务B")

    with Session(engine) as session:
        async_session = AsyncSessionAdapter(session)
        try:
            run(
                service.complete_item(
                    async_session,
                    item.id,
                    WorkQueueItemComplete(result_message="should fail"),
                )
            )
            assert False, "expected QueueItemInvalidState"
        except QueueItemInvalidState as exc:
            assert "不能执行完成" in str(exc)


def test_work_queue_enforces_max_concurrency() -> None:
    queue = create_queue("并发队列", max_concurrent=1)
    item_a = create_item(queue.id, "任务1", 10)
    item_b = create_item(queue.id, "任务2", 9)

    with Session(engine) as session:
        async_session = AsyncSessionAdapter(session)
        run(
            service.claim_item(
                async_session,
                item_a.id,
                WorkQueueItemClaim(worker_id="worker-a"),
            )
        )

    with Session(engine) as session:
        async_session = AsyncSessionAdapter(session)
        try:
            run(
                service.claim_item(
                    async_session,
                    item_b.id,
                    WorkQueueItemClaim(worker_id="worker-b"),
                )
            )
            assert False, "expected QueueConcurrencyLimitReached"
        except QueueConcurrencyLimitReached as exc:
            assert str(exc) == "队列已达到最大并发数"


def test_work_queue_reenqueue_respects_retry_limit() -> None:
    queue = create_queue("重试队列", max_retry_times=2)
    item = create_item(queue.id, "任务C")

    for index in range(2):
        with Session(engine) as session:
            async_session = AsyncSessionAdapter(session)
            run(
                service.claim_item(
                    async_session,
                    item.id,
                    WorkQueueItemClaim(worker_id="worker-a"),
                )
            )

        with Session(engine) as session:
            async_session = AsyncSessionAdapter(session)
            run(
                service.fail_item(
                    async_session,
                    item.id,
                    WorkQueueItemFail(error_message=f"fail-{index}"),
                )
            )

        with Session(engine) as session:
            async_session = AsyncSessionAdapter(session)
            run(
                service.reenqueue_item(
                    async_session,
                    item.id,
                    WorkQueueItemReenqueue(),
                )
            )

    with Session(engine) as session:
        async_session = AsyncSessionAdapter(session)
        run(
            service.claim_item(
                async_session,
                item.id,
                WorkQueueItemClaim(worker_id="worker-a"),
            )
        )

    with Session(engine) as session:
        async_session = AsyncSessionAdapter(session)
        run(
            service.fail_item(
                async_session,
                item.id,
                WorkQueueItemFail(error_message="final-fail"),
            )
        )

    with Session(engine) as session:
        async_session = AsyncSessionAdapter(session)
        try:
            run(
                service.reenqueue_item(
                    async_session,
                    item.id,
                    WorkQueueItemReenqueue(),
                )
            )
            assert False, "expected QueueItemRetryLimitExceeded"
        except QueueItemRetryLimitExceeded as exc:
            assert str(exc) == "队列项已达到最大重试次数"


def test_work_queue_processing_items_timeout_into_exception() -> None:
    queue = create_queue("超时队列", max_concurrent=1)
    item = create_item(queue.id, "超时任务")

    with Session(engine) as session:
        db_queue = session.get(WorkQueue, queue.id)
        assert db_queue is not None
        db_queue.timeout_seconds = 1
        session.add(db_queue)
        session.commit()

    with Session(engine) as session:
        async_session = AsyncSessionAdapter(session)
        run(
            service.claim_item(
                async_session,
                item.id,
                WorkQueueItemClaim(worker_id="worker-timeout"),
            )
        )

    with Session(engine) as session:
        db_item = session.get(WorkQueueItem, item.id)
        assert db_item is not None
        db_item.start_time = now_in_app_timezone() - timedelta(seconds=5)
        session.add(db_item)
        session.commit()

    with Session(engine) as session:
        async_session = AsyncSessionAdapter(session)
        items = run(service.list_items(async_session, queue_id=queue.id))
        assert len(items) == 1
        assert items[0].status == "exception"
        assert items[0].error_message == "任务处理超时"

    with Session(engine) as session:
        async_session = AsyncSessionAdapter(session)
        refreshed_queue = run(service.get_queue(async_session, queue.id))
        assert refreshed_queue.processing_items == 0
        assert refreshed_queue.failed_items == 1


def test_work_queue_timeout_handles_naive_datetime_from_sqlite() -> None:
    queue = create_queue("时区归一化队列", max_concurrent=1)
    item = create_item(queue.id, "naive 超时任务")

    with Session(engine) as session:
        db_queue = session.get(WorkQueue, queue.id)
        assert db_queue is not None
        db_queue.timeout_seconds = 1
        session.add(db_queue)
        session.commit()

    with Session(engine) as session:
        async_session = AsyncSessionAdapter(session)
        run(
            service.claim_item(
                async_session,
                item.id,
                WorkQueueItemClaim(worker_id="worker-naive-timeout"),
            )
        )

    with Session(engine) as session:
        db_item = session.get(WorkQueueItem, item.id)
        assert db_item is not None
        shanghai_now = now_in_app_timezone()
        db_item.start_time = (
            shanghai_now - timedelta(seconds=5)
        ).astimezone(ZoneInfo("Asia/Shanghai")).replace(tzinfo=None)
        session.add(db_item)
        session.commit()

    with Session(engine) as session:
        async_session = AsyncSessionAdapter(session)
        items = run(service.list_items(async_session, queue_id=queue.id))
        assert len(items) == 1
        assert items[0].status == "exception"
        assert items[0].error_message == "任务处理超时"
