from datetime import datetime, timedelta

from fastapi.concurrency import run_in_threadpool
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlmodel import select

from app.core.config import settings
from app.core.time import now_in_app_timezone
from app.crypto import encrypt_storage
from app.winrobot.client import get_yd_user_info, verify_yd_account
from app.yd_accounts.exceptions import YDAccountNotFound, YDAccountVerifyError
from app.yd_accounts.models import YDAccount
from app.yd_accounts.schemas import YDAccountPublic, YDAccountCreate, YDAccountUpdate


def _to_public(a: YDAccount) -> YDAccountPublic:
    return YDAccountPublic(
        id=a.id, name=a.name, username=a.username, status=a.status,
        last_login=a.last_login, is_default=a.is_default,
        access_token=a.access_token or "", token_expires_at=a.token_expires_at,
        created_by_name=a.created_by_user.username if a.created_by_user else None,
        created_at=a.created_at,
    )


async def list_accounts(
    session: AsyncSession,
    skip: int = 0,
    limit: int = 100,
) -> list[YDAccountPublic]:
    query = select(YDAccount).options(selectinload(YDAccount.created_by_user)).order_by(
        YDAccount.is_default.desc(), YDAccount.created_at.desc(),
    )
    result = await session.execute(query.offset(skip).limit(limit))
    return [_to_public(a) for a in result.scalars().all()]


async def get_account(session: AsyncSession, account_id: int) -> YDAccountPublic:
    result = await session.execute(
        select(YDAccount).where(YDAccount.id == account_id).options(selectinload(YDAccount.created_by_user))
    )
    a = result.scalars().first()
    if not a:
        raise YDAccountNotFound()
    return _to_public(a)


async def create_account(
    session: AsyncSession,
    data: YDAccountCreate,
    created_by_id: int,
) -> YDAccountPublic:
    username = data.username or data.account
    if not username:
        raise YDAccountVerifyError("用户名不能为空")
    if not data.password:
        raise YDAccountVerifyError("密码不能为空")

    encrypted_pwd = encrypt_storage(data.password, settings.storage_secret)

    try:
        token_info = await run_in_threadpool(verify_yd_account, username, data.password)
        access_token = token_info["access_token"]
        expires_in = token_info.get("expires_in", 7200)
        token_expires_at = now_in_app_timezone() + timedelta(seconds=expires_in)
    except ValueError as e:
        raise YDAccountVerifyError(f"影刀账号验证失败: {e}")
    except Exception as e:
        raise YDAccountVerifyError(f"影刀账号验证异常: {e}")

    name = data.name or ""
    if not name:
        try:
            user_info = await run_in_threadpool(get_yd_user_info, access_token)
            name = user_info.get("userAccount") or username
        except Exception:
            name = username

    a = YDAccount(
        name=name, username=username, password=encrypted_pwd,
        access_token=access_token, token_expires_at=token_expires_at,
        created_by_id=created_by_id,
    )
    session.add(a)
    await session.commit()
    await session.refresh(a)
    a = (await session.execute(
        select(YDAccount).where(YDAccount.id == a.id).options(selectinload(YDAccount.created_by_user))
    )).scalars().first()
    return _to_public(a)


async def update_account(
    session: AsyncSession,
    account_id: int,
    data: YDAccountUpdate,
) -> YDAccountPublic:
    result = await session.execute(
        select(YDAccount).where(YDAccount.id == account_id).options(selectinload(YDAccount.created_by_user))
    )
    a = result.scalars().first()
    if not a:
        raise YDAccountNotFound()
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(a, k, v)
    session.add(a)
    await session.commit()
    await session.refresh(a)
    return _to_public(a)


async def delete_account(session: AsyncSession, account_id: int) -> None:
    result = await session.execute(
        select(YDAccount).where(YDAccount.id == account_id).options(selectinload(YDAccount.created_by_user))
    )
    a = result.scalars().first()
    if not a:
        raise YDAccountNotFound()
    await session.delete(a)
    await session.commit()


async def connect_account(session: AsyncSession, account_id: int) -> YDAccountPublic:
    result = await session.execute(
        select(YDAccount).where(YDAccount.id == account_id).options(selectinload(YDAccount.created_by_user))
    )
    a = result.scalars().first()
    if not a:
        raise YDAccountNotFound()
    a.status = "online"
    a.last_login = now_in_app_timezone()
    session.add(a)
    await session.commit()
    await session.refresh(a)
    return _to_public(a)


async def disconnect_account(session: AsyncSession, account_id: int) -> YDAccountPublic:
    result = await session.execute(
        select(YDAccount).where(YDAccount.id == account_id).options(selectinload(YDAccount.created_by_user))
    )
    a = result.scalars().first()
    if not a:
        raise YDAccountNotFound()
    a.status = "offline"
    session.add(a)
    await session.commit()
    await session.refresh(a)
    return _to_public(a)


async def set_default_account(session: AsyncSession, account_id: int) -> YDAccountPublic:
    result = await session.execute(
        select(YDAccount).where(YDAccount.id == account_id).options(selectinload(YDAccount.created_by_user))
    )
    a = result.scalars().first()
    if not a:
        raise YDAccountNotFound()
    all_result = await session.execute(select(YDAccount))
    for acc in all_result.scalars().all():
        acc.is_default = False
        session.add(acc)
    a.is_default = True
    session.add(a)
    await session.commit()
    await session.refresh(a)
    return _to_public(a)
