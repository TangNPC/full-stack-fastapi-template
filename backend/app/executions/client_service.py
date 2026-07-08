from datetime import datetime
from sqlalchemy import delete, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.core.time import now_in_app_timezone
from app.executions.models import ClientExecution, ClientExecutionLog

ENGINE_IDLE_RESULT_MESSAGE = "Engine reported idle before CMD_RESULT was received."


def _utcnow() -> datetime:
    return now_in_app_timezone()


def _normalize_datetime_pair(started_at: datetime, finished_at: datetime) -> tuple[datetime, datetime]:
    """Normalize datetime pair so subtraction works across SQLite naive values."""
    if started_at.tzinfo is None and finished_at.tzinfo is not None:
        return started_at.replace(tzinfo=finished_at.tzinfo), finished_at
    if started_at.tzinfo is not None and finished_at.tzinfo is None:
        return started_at, finished_at.replace(tzinfo=started_at.tzinfo)
    return started_at, finished_at


async def create_client_execution(
    session: AsyncSession,
    client_id: str,
    client_name: str,
    app_id: str,
    app_name: str,
    params: dict | None = None,
) -> ClientExecution:
    """Create a new client execution record."""
    now = _utcnow()
    execution = ClientExecution(
        client_id=client_id,
        client_name=client_name,
        app_id=app_id,
        app_name=app_name,
        params=params or {},
        status="running",
        started_at=now,
    )
    session.add(execution)
    await session.commit()
    await session.refresh(execution)
    return execution


async def finish_client_execution(
    session: AsyncSession,
    execution_id: int,
    status: str,
    result_message: str | None = None,
    extra_info: str | None = None,
    append_result_log: bool = True,
) -> ClientExecution | None:
    """Mark a client execution as completed (success/failed)."""
    execution = await session.get(ClientExecution, execution_id)
    if not execution:
        return None

    if execution.finished_at is not None:
        if (
            execution.status == status
            and execution.result_message == result_message
            and execution.extra_info == extra_info
        ):
            return execution

        can_override_idle_fallback = (
            execution.status == "failed"
            and execution.result_message == ENGINE_IDLE_RESULT_MESSAGE
            and result_message
            and result_message != ENGINE_IDLE_RESULT_MESSAGE
        )
        if not can_override_idle_fallback:
            return execution

        await session.execute(
            delete(ClientExecutionLog).where(
                ClientExecutionLog.execution_id == execution_id,
                ClientExecutionLog.message == f"[ERROR] {ENGINE_IDLE_RESULT_MESSAGE}",
            )
        )

    now = _utcnow()
    execution.status = status
    execution.finished_at = now
    if execution.started_at:
        started_at, finished_at = _normalize_datetime_pair(execution.started_at, now)
        execution.duration = int((finished_at - started_at).total_seconds())
    if result_message:
        execution.result_message = result_message
    if extra_info:
        execution.extra_info = extra_info
    session.add(execution)
    if result_message and append_result_log:
        level = "RESULT" if status == "success" else "ERROR"
        session.add(
            ClientExecutionLog(
                execution_id=execution_id,
                message=f"[{level}] {result_message}",
                created_at=now,
            )
        )
    await session.commit()
    await session.refresh(execution)
    return execution


async def append_execution_logs(
    session: AsyncSession,
    execution_id: int,
    messages: list[str],
) -> None:
    """Append log entries to a client execution."""
    now = _utcnow()
    for msg in messages:
        log = ClientExecutionLog(
            execution_id=execution_id,
            message=msg,
            created_at=now,
        )
        session.add(log)
    await session.commit()


async def list_client_executions(
    session: AsyncSession,
    client_id: str | None = None,
    skip: int = 0,
    limit: int = 50,
) -> list[ClientExecution]:
    """List client executions, optionally filtered by client_id."""
    query = select(ClientExecution)
    if client_id:
        query = query.where(ClientExecution.client_id == client_id)
    query = query.order_by(ClientExecution.created_at.desc())
    result = await session.execute(query.offset(skip).limit(limit))
    return list(result.scalars().all())


async def count_client_executions(
    session: AsyncSession,
    client_id: str | None = None,
) -> int:
    """Count client executions, optionally filtered by client_id."""
    query = select(func.count()).select_from(ClientExecution)
    if client_id:
        query = query.where(ClientExecution.client_id == client_id)
    result = await session.execute(query)
    return int(result.scalar_one())


async def get_latest_running_client_execution(
    session: AsyncSession,
    client_id: str,
) -> ClientExecution | None:
    """Get the latest running execution for a specific client."""
    result = await session.execute(
        select(ClientExecution)
        .where(
            ClientExecution.client_id == client_id,
            ClientExecution.status == "running",
        )
        .order_by(ClientExecution.created_at.desc())
        .limit(1)
    )
    return result.scalars().first()


async def get_client_execution(
    session: AsyncSession,
    execution_id: int,
) -> ClientExecution | None:
    """Get a single client execution."""
    return await session.get(ClientExecution, execution_id)


async def get_client_execution_logs(
    session: AsyncSession,
    execution_id: int,
    skip: int = 0,
    limit: int = 500,
) -> list[ClientExecutionLog]:
    """Get logs for a client execution."""
    execution = await session.get(ClientExecution, execution_id)
    if not execution:
        return []

    query = (
        select(ClientExecutionLog)
        .where(ClientExecutionLog.execution_id == execution_id)
        .order_by(ClientExecutionLog.created_at.asc(), ClientExecutionLog.id.asc())
    )
    if execution.started_at:
        query = query.where(ClientExecutionLog.created_at >= execution.started_at)
    if execution.finished_at:
        query = query.where(ClientExecutionLog.created_at <= execution.finished_at)

    result = await session.execute(query.offset(skip).limit(limit))
    return list(result.scalars().all())


async def count_client_execution_logs(
    session: AsyncSession,
    execution_id: int,
) -> int:
    """Count logs for a client execution within its active time range."""
    execution = await session.get(ClientExecution, execution_id)
    if not execution:
        return 0

    query = select(func.count()).select_from(ClientExecutionLog).where(
        ClientExecutionLog.execution_id == execution_id
    )
    if execution.started_at:
        query = query.where(ClientExecutionLog.created_at >= execution.started_at)
    if execution.finished_at:
        query = query.where(ClientExecutionLog.created_at <= execution.finished_at)

    result = await session.execute(query)
    return int(result.scalar_one() or 0)


async def search_client_execution_logs(
    session: AsyncSession,
    execution_id: int,
    query_text: str,
    limit: int = 200,
) -> tuple[int, list[tuple[int, int, int, datetime | None]]]:
    """Search all logs for an execution and return match positions."""
    keyword = query_text.strip().lower()
    if not keyword:
        return 0, []

    execution = await session.get(ClientExecution, execution_id)
    if not execution:
        return 0, []

    base_query = select(
        ClientExecutionLog.id.label("id"),
        ClientExecutionLog.execution_id.label("execution_id"),
        ClientExecutionLog.created_at.label("created_at"),
        ClientExecutionLog.message.label("message"),
        (
            func.row_number().over(
                order_by=(ClientExecutionLog.created_at.asc(), ClientExecutionLog.id.asc())
            )
            - 1
        ).label("position"),
    ).where(ClientExecutionLog.execution_id == execution_id)
    if execution.started_at:
        base_query = base_query.where(ClientExecutionLog.created_at >= execution.started_at)
    if execution.finished_at:
        base_query = base_query.where(ClientExecutionLog.created_at <= execution.finished_at)

    ordered_logs = base_query.subquery()
    match_filter = func.lower(func.coalesce(ordered_logs.c.message, "")).contains(keyword)

    count_result = await session.execute(
        select(func.count()).select_from(ordered_logs).where(match_filter)
    )
    total_matches = int(count_result.scalar_one() or 0)
    if total_matches == 0:
        return 0, []

    matches_result = await session.execute(
        select(
            ordered_logs.c.position,
            ordered_logs.c.id,
            ordered_logs.c.execution_id,
            ordered_logs.c.created_at,
        )
        .where(match_filter)
        .order_by(ordered_logs.c.position.asc())
        .limit(limit)
    )
    matches = [
        (
            int(row.position),
            int(row.id),
            int(row.execution_id),
            row.created_at,
        )
        for row in matches_result
    ]
    return total_matches, matches


async def delete_client_execution(
    session: AsyncSession,
    execution_id: int,
) -> bool:
    execution = await session.get(ClientExecution, execution_id)
    if not execution:
        return False
    await session.execute(
        delete(ClientExecutionLog).where(ClientExecutionLog.execution_id == execution_id)
    )
    await session.delete(execution)
    await session.commit()
    return True
