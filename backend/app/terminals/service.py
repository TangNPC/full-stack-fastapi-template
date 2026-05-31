import secrets
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlmodel import select

from app.core.time import now_in_app_timezone
from app.terminals.exceptions import TokenNotFound
from app.terminals.models import TerminalToken
from app.terminals.schemas import (
    TerminalTokenPublic, TerminalTokenCreate, TerminalTokenUpdate,
)


def _to_public(t: TerminalToken) -> TerminalTokenPublic:
    return TerminalTokenPublic(
        id=t.id, name=t.name, token=t.token, is_active=t.is_active,
        last_used_at=t.last_used_at, bind_machine=t.bind_machine,
        created_by_name=t.created_by_user.username if t.created_by_user else None,
        created_at=t.created_at, updated_at=t.updated_at,
    )


async def list_tokens(
    session: AsyncSession,
    skip: int = 0,
    limit: int = 100,
) -> list[TerminalTokenPublic]:
    query = select(TerminalToken).options(
        selectinload(TerminalToken.created_by_user)
    ).order_by(TerminalToken.created_at.desc())
    result = await session.execute(query.offset(skip).limit(limit))
    return [_to_public(t) for t in result.scalars().all()]


async def get_token(session: AsyncSession, token_id: int) -> TerminalTokenPublic:
    result = await session.execute(
        select(TerminalToken).where(TerminalToken.id == token_id).options(
            selectinload(TerminalToken.created_by_user)
        )
    )
    t = result.scalars().first()
    if not t:
        raise TokenNotFound()
    return _to_public(t)


async def create_token(
    session: AsyncSession,
    data: TerminalTokenCreate,
    created_by_id: int,
) -> TerminalTokenPublic:
    t = TerminalToken(
        name=data.name,
        token=secrets.token_hex(24),
        created_by_id=created_by_id,
    )
    session.add(t)
    await session.commit()
    await session.refresh(t)
    t = (await session.execute(
        select(TerminalToken).where(TerminalToken.id == t.id).options(
            selectinload(TerminalToken.created_by_user)
        )
    )).scalars().first()
    return _to_public(t)


async def update_token(
    session: AsyncSession,
    token_id: int,
    data: TerminalTokenUpdate,
) -> TerminalTokenPublic:
    result = await session.execute(
        select(TerminalToken).where(TerminalToken.id == token_id).options(
            selectinload(TerminalToken.created_by_user)
        )
    )
    t = result.scalars().first()
    if not t:
        raise TokenNotFound()
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(t, k, v)
    session.add(t)
    await session.commit()
    await session.refresh(t)
    t = (await session.execute(
        select(TerminalToken).where(TerminalToken.id == token_id).options(
            selectinload(TerminalToken.created_by_user)
        )
    )).scalars().first()
    return _to_public(t)


async def delete_token(session: AsyncSession, token_id: int) -> None:
    t = await session.get(TerminalToken, token_id)
    if not t:
        raise TokenNotFound()
    await session.delete(t)
    await session.commit()


async def unbind_token(session: AsyncSession, token_id: int) -> TerminalTokenPublic:
    t = await session.get(TerminalToken, token_id)
    if not t:
        raise TokenNotFound()
    t.bind_machine = None
    session.add(t)
    await session.commit()
    await session.refresh(t)
    t = (await session.execute(
        select(TerminalToken).where(TerminalToken.id == t.id).options(
            selectinload(TerminalToken.created_by_user)
        )
    )).scalars().first()
    return _to_public(t)


async def verify_token(
    session: AsyncSession,
    token_value: str,
    client_id: str = "",
) -> dict:
    result = await session.execute(
        select(TerminalToken).where(
            TerminalToken.token == token_value,
            TerminalToken.is_active == True,
        )
    )
    token = result.scalars().first()
    if not token:
        return {"valid": False, "message": "令牌无效或已禁用"}
    if client_id and token.bind_machine and token.bind_machine != client_id:
        return {"valid": False, "message": "令牌已绑定到其它机器"}
    token.last_used_at = now_in_app_timezone()
    if client_id and not token.bind_machine:
        token.bind_machine = client_id
    session.add(token)
    await session.commit()
    return {"valid": True, "name": token.name, "bind_machine": token.bind_machine}
