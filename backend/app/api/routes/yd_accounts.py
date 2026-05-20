from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Query
from sqlmodel import select

from app.api.deps import SessionDep, CurrentUser
from app.models import (
    YDAccount, YDAccountPublic, YDAccountCreate, YDAccountUpdate,
)
from app.winrobot import verify_yd_account

router = APIRouter(prefix="/yd-accounts", tags=["yd-accounts"])


def _to_public(a: YDAccount) -> YDAccountPublic:
    return YDAccountPublic(
        id=a.id, name=a.name, username=a.username, status=a.status,
        last_login=a.last_login, is_default=a.is_default,
        access_token=a.access_token or "", token_expires_at=a.token_expires_at,
        created_by_name=a.created_by_user.username if a.created_by_user else None,
        created_at=a.created_at,
    )


@router.get("", response_model=list[YDAccountPublic])
def list_accounts(
    session: SessionDep,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    query = select(YDAccount).order_by(YDAccount.is_default.desc(), YDAccount.created_at.desc())
    accounts = session.exec(query.offset(skip).limit(limit)).all()
    return [_to_public(a) for a in accounts]


@router.get("/{account_id}", response_model=YDAccountPublic)
def get_account(account_id: int, session: SessionDep):
    a = session.get(YDAccount, account_id)
    if not a:
        raise HTTPException(status_code=404, detail="账号不存在")
    return _to_public(a)


@router.post("", response_model=YDAccountPublic, status_code=201)
def create_account(data: YDAccountCreate, session: SessionDep, current_user: CurrentUser):
    username = data.username or data.account
    if not username:
        raise HTTPException(status_code=400, detail="用户名不能为空")
    if not data.password:
        raise HTTPException(status_code=400, detail="密码不能为空")

    from app.core.config import settings
    from app.crypto import encrypt_storage
    # AES加密密码存储
    encrypted_pwd = encrypt_storage(data.password, settings.SECRET_KEY)

    # 验证登录并获取 access_token
    try:
        token_info = verify_yd_account(username, data.password)
        access_token = token_info["access_token"]
        expires_in = token_info.get("expires_in", 7200)
        token_expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"影刀账号验证失败: {e}")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"影刀账号验证异常: {e}")

    # 如果 name 为空，从 Winrobot API 获取昵称（userAccount）
    name = data.name or ""
    if not name:
        try:
            from app.winrobot import get_yd_user_info
            user_info = get_yd_user_info(access_token)
            name = user_info.get("userAccount") or username
        except Exception:
            name = username

    a = YDAccount(
        name=name, username=username, password=encrypted_pwd,
        access_token=access_token, token_expires_at=token_expires_at,
        created_by_id=current_user.id,
    )
    session.add(a)
    session.commit()
    session.refresh(a)
    return _to_public(a)


@router.put("/{account_id}", response_model=YDAccountPublic)
def update_account(account_id: int, data: YDAccountUpdate, session: SessionDep):
    a = session.get(YDAccount, account_id)
    if not a:
        raise HTTPException(status_code=404, detail="账号不存在")
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(a, k, v)
    session.add(a)
    session.commit()
    session.refresh(a)
    return _to_public(a)


@router.delete("/{account_id}", status_code=204)
def delete_account(account_id: int, session: SessionDep):
    a = session.get(YDAccount, account_id)
    if not a:
        raise HTTPException(status_code=404, detail="账号不存在")
    session.delete(a)
    session.commit()


@router.post("/{account_id}/connect", response_model=YDAccountPublic)
def connect_account(account_id: int, session: SessionDep):
    a = session.get(YDAccount, account_id)
    if not a:
        raise HTTPException(status_code=404, detail="账号不存在")
    a.status = "online"
    a.last_login = datetime.now(timezone.utc)
    session.add(a)
    session.commit()
    session.refresh(a)
    return _to_public(a)


@router.post("/{account_id}/disconnect", response_model=YDAccountPublic)
def disconnect_account(account_id: int, session: SessionDep):
    a = session.get(YDAccount, account_id)
    if not a:
        raise HTTPException(status_code=404, detail="账号不存在")
    a.status = "offline"
    session.add(a)
    session.commit()
    session.refresh(a)
    return _to_public(a)


@router.post("/{account_id}/set_default", response_model=YDAccountPublic)
def set_default_account(account_id: int, session: SessionDep):
    a = session.get(YDAccount, account_id)
    if not a:
        raise HTTPException(status_code=404, detail="账号不存在")
    # unset all defaults
    all_accounts = session.exec(select(YDAccount)).all()
    for acc in all_accounts:
        acc.is_default = False
        session.add(acc)
    a.is_default = True
    session.add(a)
    session.commit()
    session.refresh(a)
    return _to_public(a)
