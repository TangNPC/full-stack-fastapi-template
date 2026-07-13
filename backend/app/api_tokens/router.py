from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import AsyncSessionDep, CurrentUserAsync, has_permission
from app.api_tokens import service
from app.api_tokens.schemas import (
    ApiTokenCreate,
    ApiTokenCreateResult,
    ApiTokenPublic,
)

router = APIRouter(prefix="/api-tokens", tags=["apiTokens"])
ApiTokenPermission = Annotated[object, Depends(has_permission("api_tokens"))]


@router.get("", response_model=list[ApiTokenPublic])
async def list_api_tokens(
    session: AsyncSessionDep,
    _: ApiTokenPermission,
    current_user: CurrentUserAsync,
):
    return await service.list_api_tokens(session, current_user)


@router.post("", response_model=ApiTokenCreateResult, status_code=201)
async def create_api_token(
    data: ApiTokenCreate,
    session: AsyncSessionDep,
    _: ApiTokenPermission,
    current_user: CurrentUserAsync,
):
    return await service.create_api_token(session, current_user, data)


@router.post("/{token_id}/revoke", response_model=ApiTokenPublic)
async def revoke_api_token(
    token_id: int,
    session: AsyncSessionDep,
    _: ApiTokenPermission,
    current_user: CurrentUserAsync,
):
    return await service.revoke_api_token(session, current_user, token_id)
