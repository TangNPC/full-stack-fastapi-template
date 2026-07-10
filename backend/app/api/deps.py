from collections.abc import AsyncGenerator
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession as SAAsyncSession
from sqlmodel import select

from app.auth.models import User
from app.auth.schemas import TokenPayload
from app.core import security
from app.core.config import settings
from app.core.db import get_async_session
from app.features.service import get_assignable_permission_keys
from app.roles.models import Role, UserProfile

reusable_oauth2 = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_STR}/auth/login"
)

TokenDep = Annotated[str, Depends(reusable_oauth2)]


# ── Async dependencies ─────────────────────────────────────────────────

AsyncSessionDep = Annotated[SAAsyncSession, Depends(get_async_session)]


async def get_current_user_async(
    session: AsyncSessionDep, token: TokenDep,
) -> User:
    try:
        payload = jwt.decode(
            token, settings.jwt_secret, algorithms=[security.ALGORITHM]
        )
        token_data = TokenPayload(**payload)
    except (InvalidTokenError, ValidationError):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Could not validate credentials",
        )
    user = await session.get(User, int(token_data.sub))
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    return user


CurrentUserAsync = Annotated[User, Depends(get_current_user_async)]


def has_permission_async(permission_key: str):
    async def _check(
        current_user: CurrentUserAsync, session: AsyncSessionDep,
    ) -> User:
        if current_user.is_superuser:
            return current_user
        result = await session.execute(
            select(UserProfile).where(UserProfile.user_id == current_user.id)
        )
        profile = result.scalars().first()
        if not profile or not profile.role_id:
            raise HTTPException(status_code=403, detail="No role assigned")
        role = await session.get(Role, profile.role_id)
        if not role or not role.permissions.get(permission_key, False):
            raise HTTPException(
                status_code=403, detail=f"Missing permission: {permission_key}"
            )
        return current_user

    return _check


async def get_user_permissions_async(
    current_user: CurrentUserAsync, session: AsyncSessionDep,
) -> dict:
    assignable_keys = await get_assignable_permission_keys(session)
    if current_user.is_superuser:
        return {k: True for k in assignable_keys}
    result = await session.execute(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )
    profile = result.scalars().first()
    if profile and profile.role_id:
        role = await session.get(Role, profile.role_id)
        if role:
            return role.permissions
    return {}


async def get_user_role_name_async(
    current_user: CurrentUserAsync, session: AsyncSessionDep,
) -> str | None:
    if current_user.is_superuser:
        return "超级管理员"
    result = await session.execute(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )
    profile = result.scalars().first()
    if profile and profile.role_id:
        role = await session.get(Role, profile.role_id)
        if role:
            return role.name
    return None


def get_current_active_superuser(current_user: CurrentUserAsync) -> User:
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=403, detail="The user doesn't have enough privileges"
        )
    return current_user


# Backward-compatible aliases for modules that still import the legacy names.
CurrentUser = CurrentUserAsync
has_permission = has_permission_async
get_user_permissions = get_user_permissions_async
get_user_role_name = get_user_role_name_async
