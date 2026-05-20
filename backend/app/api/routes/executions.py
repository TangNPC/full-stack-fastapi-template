from fastapi import APIRouter, HTTPException, Query
from sqlmodel import select, func

from app.api.deps import SessionDep, CurrentUser
from app.models import (
    TaskExecution, TaskExecutionPublic, TaskLog, TaskLogPublic,
    App, Shop, Platform,
)

router = APIRouter(prefix="/executions", tags=["executions"])


def _to_public(e: TaskExecution, session) -> TaskExecutionPublic:
    app = session.get(App, e.app_id) if e.app_id else None
    shop = session.get(Shop, e.shop_id) if e.shop_id else None
    platform = session.get(Platform, shop.platform_id) if shop and shop.platform_id else None
    return TaskExecutionPublic(
        id=e.id, execution_date=e.execution_date, status=e.status,
        start_time=e.start_time, end_time=e.end_time, duration=e.duration,
        retry_count=e.retry_count, last_retry_time=e.last_retry_time,
        result_message=e.result_message, error_message=e.error_message,
        error_traceback=e.error_traceback, extra_data=e.extra_data,
        executor_ip=e.executor_ip, executor_hostname=e.executor_hostname,
        executed_by_id=e.executed_by_id, app_id=e.app_id, shop_id=e.shop_id,
        task_name=app.name if app else None,
        task_type=app.task_type if app else None,
        shop_name=shop.name if shop else None,
        platform_name=platform.name if platform else None,
        executed_by_name=e.executed_by_user.username if e.executed_by_user else None,
        created_at=e.created_at,
    )


@router.get("", response_model=list[TaskExecutionPublic])
def list_executions(
    session: SessionDep,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    app_id: int | None = None,
    shop_id: int | None = None,
    status: str | None = None,
):
    query = select(TaskExecution)
    if app_id:
        query = query.where(TaskExecution.app_id == app_id)
    if shop_id:
        query = query.where(TaskExecution.shop_id == shop_id)
    if status:
        query = query.where(TaskExecution.status == status)
    query = query.order_by(TaskExecution.execution_date.desc(), TaskExecution.created_at.desc())
    executions = session.exec(query.offset(skip).limit(limit)).all()
    return [_to_public(e, session) for e in executions]


@router.get("/{execution_id}", response_model=TaskExecutionPublic)
def get_execution(execution_id: int, session: SessionDep):
    e = session.get(TaskExecution, execution_id)
    if not e:
        raise HTTPException(status_code=404, detail="执行记录不存在")
    return _to_public(e, session)


@router.get("/{execution_id}/logs", response_model=list[TaskLogPublic])
def get_execution_logs(execution_id: int, session: SessionDep):
    e = session.get(TaskExecution, execution_id)
    if not e:
        raise HTTPException(status_code=404, detail="执行记录不存在")
    logs = session.exec(
        select(TaskLog).where(TaskLog.execution_id == execution_id).order_by(TaskLog.created_at.desc())
    ).all()
    return [TaskLogPublic(**l.model_dump(), execution_id=l.execution_id) for l in logs]
