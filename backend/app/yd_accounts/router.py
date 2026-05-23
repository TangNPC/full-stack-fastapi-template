from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.deps import AsyncSessionDep, CurrentUserAsync, has_permission
from app.yd_accounts import service
from app.yd_accounts.exceptions import YDAccountNotFound, YDAccountVerifyError
from app.yd_accounts.schemas import YDAccountPublic, YDAccountCreate, YDAccountUpdate

router = APIRouter(prefix="/yd-accounts", tags=["yd-accounts"])
YdAccountsPermission = Annotated[object, Depends(has_permission("yd_accounts"))]


@router.get("", response_model=list[YDAccountPublic])
async def list_accounts(
    session: AsyncSessionDep,
    _: YdAccountsPermission,
    current_user: CurrentUserAsync,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    return await service.list_accounts(session, skip=skip, limit=limit)


@router.get("/{account_id}", response_model=YDAccountPublic)
async def get_account(
    account_id: int,
    session: AsyncSessionDep,
    _: YdAccountsPermission,
    current_user: CurrentUserAsync,
):
    try:
        return await service.get_account(session, account_id)
    except YDAccountNotFound:
        raise HTTPException(status_code=404, detail="账号不存在")


@router.post("", response_model=YDAccountPublic, status_code=201)
async def create_account(
    data: YDAccountCreate,
    session: AsyncSessionDep,
    _: YdAccountsPermission,
    current_user: CurrentUserAsync,
):
    try:
        return await service.create_account(session, data, current_user.id)
    except YDAccountVerifyError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/{account_id}", response_model=YDAccountPublic)
async def update_account(
    account_id: int,
    data: YDAccountUpdate,
    session: AsyncSessionDep,
    _: YdAccountsPermission,
    current_user: CurrentUserAsync,
):
    try:
        return await service.update_account(session, account_id, data)
    except YDAccountNotFound:
        raise HTTPException(status_code=404, detail="账号不存在")


@router.delete("/{account_id}", status_code=204)
async def delete_account(
    account_id: int,
    session: AsyncSessionDep,
    _: YdAccountsPermission,
    current_user: CurrentUserAsync,
):
    try:
        await service.delete_account(session, account_id)
    except YDAccountNotFound:
        raise HTTPException(status_code=404, detail="账号不存在")


@router.post("/{account_id}/connect", response_model=YDAccountPublic)
async def connect_account(
    account_id: int,
    session: AsyncSessionDep,
    _: YdAccountsPermission,
    current_user: CurrentUserAsync,
):
    try:
        return await service.connect_account(session, account_id)
    except YDAccountNotFound:
        raise HTTPException(status_code=404, detail="账号不存在")


@router.post("/{account_id}/disconnect", response_model=YDAccountPublic)
async def disconnect_account(
    account_id: int,
    session: AsyncSessionDep,
    _: YdAccountsPermission,
    current_user: CurrentUserAsync,
):
    try:
        return await service.disconnect_account(session, account_id)
    except YDAccountNotFound:
        raise HTTPException(status_code=404, detail="账号不存在")


@router.post("/{account_id}/set_default", response_model=YDAccountPublic)
async def set_default_account(
    account_id: int,
    session: AsyncSessionDep,
    _: YdAccountsPermission,
    current_user: CurrentUserAsync,
):
    try:
        return await service.set_default_account(session, account_id)
    except YDAccountNotFound:
        raise HTTPException(status_code=404, detail="账号不存在")
