from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.api.deps import AsyncSessionDep, CurrentUserAsync, has_permission
from app.auth import service
from app.auth.schemas import (
    UserCreate, UserPublic, ChangePasswordIn,
    Token, LoginIn, Message, UserPermissionsOut,
)

router = APIRouter(prefix="/auth", tags=["auth"])
AccountPermission = Annotated[object, Depends(has_permission("account"))]


@router.post("/register", response_model=UserPublic)
async def register(session: AsyncSessionDep, data: UserCreate):
    return await service.register(session, data)


@router.post("/login", response_model=Token)
async def login(request: Request, session: AsyncSessionDep, data: LoginIn):
    return await service.login(session, data, request)


@router.post("/refresh", response_model=Token)
async def refresh_token(session: AsyncSessionDep, refresh: str = ""):
    return await service.refresh_token(session, refresh)


@router.get("/profile", response_model=UserPermissionsOut)
async def get_profile(
    request: Request,
    current_user: CurrentUserAsync,
    session: AsyncSessionDep,
):
    return await service.get_profile(current_user, session, request=request)


@router.patch("/profile", response_model=UserPublic)
async def update_profile(
    current_user: CurrentUserAsync, session: AsyncSessionDep,
    _: AccountPermission,
    username: str | None = None, email: str | None = None,
    first_name: str | None = None, last_name: str | None = None,
):
    return await service.update_profile(
        current_user, session,
        username=username, email=email,
        first_name=first_name, last_name=last_name,
    )


@router.post("/change-password", response_model=Message)
async def change_password(
    current_user: CurrentUserAsync, session: AsyncSessionDep,
    _: AccountPermission,
    data: ChangePasswordIn,
):
    return await service.change_password(current_user, session, data)


@router.get("/permissions", response_model=UserPermissionsOut)
async def get_permissions(
    request: Request,
    current_user: CurrentUserAsync,
    session: AsyncSessionDep,
):
    return await service.get_permissions(current_user, session, request=request)


@router.delete("/profile", response_model=Message)
async def delete_profile(
    current_user: CurrentUserAsync, session: AsyncSessionDep,
    _: AccountPermission,
):
    return await service.delete_profile(current_user, session)
