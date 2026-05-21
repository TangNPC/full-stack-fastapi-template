from datetime import datetime
from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.core.time import now_in_app_timezone
from app.executions.models import ClientExecution, ClientExecutionLog


def _utcnow() -> datetime:
    return now_in_app_timezone()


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
) -> ClientExecution | None:
    """Mark a client execution as completed (success/failed)."""
    execution = await session.get(ClientExecution, execution_id)
    if not execution:
        return None
    now = _utcnow()
    execution.status = status
    execution.finished_at = now
    if execution.started_at:
        execution.duration = int((now - execution.started_at).total_seconds())
    if result_message:
        execution.result_message = result_message
    if extra_info:
        execution.extra_info = extra_info
    session.add(execution)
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
    result = await session.execute(
        select(ClientExecutionLog)
        .where(ClientExecutionLog.execution_id == execution_id)
        .order_by(ClientExecutionLog.created_at.asc())
        .offset(skip)
        .limit(limit)
    )
    return list(result.scalars().all())


async def delete_client_execution(
    session: AsyncSession,
    execution_id: int,
) -> bool:
    execution = await session.get(ClientExecution, execution_id)
    if not execution:
        return False
    await session.delete(execution)
    await session.commit()
    return True
