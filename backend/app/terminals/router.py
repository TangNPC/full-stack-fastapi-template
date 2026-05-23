from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.deps import AsyncSessionDep, CurrentUserAsync, has_permission
from app.terminals import service
from app.terminals.dependencies import TokenById
from app.terminals.exceptions import TokenNotFound
from app.terminals.schemas import (
    TerminalTokenPublic, TerminalTokenCreate,
    TerminalTokenUpdate, TerminalTokenVerifyIn, TerminalTokenVerifyResponse,
)

router = APIRouter(prefix="/terminal-tokens", tags=["terminal-tokens"])
RemotePermission = Annotated[object, Depends(has_permission("remote"))]


@router.get("", response_model=list[TerminalTokenPublic])
async def list_tokens(
    session: AsyncSessionDep,
    _: RemotePermission,
    current_user: CurrentUserAsync,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    return await service.list_tokens(session, skip=skip, limit=limit)


@router.get("/{token_id}", response_model=TerminalTokenPublic)
async def get_token(
    token_id: int,
    session: AsyncSessionDep,
    _: RemotePermission,
    current_user: CurrentUserAsync,
):
    try:
        return await service.get_token(session, token_id)
    except TokenNotFound:
        raise HTTPException(status_code=404, detail="令牌不存在")


@router.post("", response_model=TerminalTokenPublic, status_code=201)
async def create_token(
    data: TerminalTokenCreate,
    session: AsyncSessionDep,
    _: RemotePermission,
    current_user: CurrentUserAsync,
):
    return await service.create_token(session, data, current_user.id)


@router.patch("/{token_id}", response_model=TerminalTokenPublic)
async def update_token(
    token_id: int,
    data: TerminalTokenUpdate,
    session: AsyncSessionDep,
    _: RemotePermission,
    current_user: CurrentUserAsync,
):
    try:
        return await service.update_token(session, token_id, data)
    except TokenNotFound:
        raise HTTPException(status_code=404, detail="令牌不存在")


@router.delete("/{token_id}", status_code=204)
async def delete_token(
    token_id: int,
    session: AsyncSessionDep,
    _: RemotePermission,
    current_user: CurrentUserAsync,
):
    try:
        await service.delete_token(session, token_id)
    except TokenNotFound:
        raise HTTPException(status_code=404, detail="令牌不存在")


@router.post("/{token_id}/unbind", response_model=TerminalTokenPublic)
async def unbind_token(
    token_id: int,
    session: AsyncSessionDep,
    _: RemotePermission,
    current_user: CurrentUserAsync,
):
    try:
        return await service.unbind_token(session, token_id)
    except TokenNotFound:
        raise HTTPException(status_code=404, detail="令牌不存在")


@router.post("/verify", response_model=TerminalTokenVerifyResponse)
async def verify_token(data: TerminalTokenVerifyIn, session: AsyncSessionDep):
    result = await service.verify_token(session, data.token, data.clientId or "")
    if not result["valid"]:
        raise HTTPException(status_code=401, detail=result.get("message", "令牌无效"))
    return result
