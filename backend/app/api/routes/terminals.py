from fastapi import APIRouter, HTTPException, Query
from sqlmodel import select

from app.api.deps import SessionDep, CurrentUser
from app.models import (
    TerminalToken, TerminalTokenPublic, TerminalTokenCreate,
    TerminalTokenUpdate, TerminalTokenVerifyIn,
)

router = APIRouter(prefix="/terminal-tokens", tags=["terminal-tokens"])


def _to_public(t: TerminalToken) -> TerminalTokenPublic:
    return TerminalTokenPublic(
        id=t.id, name=t.name, token=t.token, is_active=t.is_active,
        last_used_at=t.last_used_at, bind_machine=t.bind_machine,
        created_by_name=t.created_by_user.username if t.created_by_user else None,
        created_at=t.created_at, updated_at=t.updated_at,
    )


@router.get("", response_model=list[TerminalTokenPublic])
def list_tokens(
    session: SessionDep,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    query = select(TerminalToken).order_by(TerminalToken.created_at.desc())
    tokens = session.exec(query.offset(skip).limit(limit)).all()
    return [_to_public(t) for t in tokens]


@router.get("/{token_id}", response_model=TerminalTokenPublic)
def get_token(token_id: int, session: SessionDep):
    t = session.get(TerminalToken, token_id)
    if not t:
        raise HTTPException(status_code=404, detail="令牌不存在")
    return _to_public(t)


@router.post("", response_model=TerminalTokenPublic, status_code=201)
def create_token(data: TerminalTokenCreate, session: SessionDep, current_user: CurrentUser):
    import secrets
    t = TerminalToken(
        name=data.name,
        token=secrets.token_hex(24),  # 48-char hex string
        created_by_id=current_user.id,
    )
    session.add(t)
    session.commit()
    session.refresh(t)
    return _to_public(t)


@router.patch("/{token_id}", response_model=TerminalTokenPublic)
def update_token(token_id: int, data: TerminalTokenUpdate, session: SessionDep):
    t = session.get(TerminalToken, token_id)
    if not t:
        raise HTTPException(status_code=404, detail="令牌不存在")
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(t, k, v)
    session.add(t)
    session.commit()
    session.refresh(t)
    return _to_public(t)


@router.delete("/{token_id}", status_code=204)
def delete_token(token_id: int, session: SessionDep):
    t = session.get(TerminalToken, token_id)
    if not t:
        raise HTTPException(status_code=404, detail="令牌不存在")
    session.delete(t)
    session.commit()


@router.post("/{token_id}/unbind", response_model=TerminalTokenPublic)
def unbind_token(token_id: int, session: SessionDep):
    t = session.get(TerminalToken, token_id)
    if not t:
        raise HTTPException(status_code=404, detail="令牌不存在")
    t.bind_machine = None
    session.add(t)
    session.commit()
    session.refresh(t)
    return _to_public(t)


@router.post("/verify", response_model=dict)
def verify_token(data: TerminalTokenVerifyIn, session: SessionDep):
    """Terminal client token verification endpoint"""
    token = session.exec(
        select(TerminalToken).where(
            TerminalToken.token == data.token,
            TerminalToken.is_active == True,
        )
    ).first()
    if not token:
        raise HTTPException(status_code=401, detail="令牌无效或已禁用")
    from datetime import datetime, timezone
    token.last_used_at = datetime.now(timezone.utc)
    if data.clientId and not token.bind_machine:
        token.bind_machine = data.clientId
    session.add(token)
    session.commit()
    return {"valid": True, "name": token.name, "bind_machine": token.bind_machine}
