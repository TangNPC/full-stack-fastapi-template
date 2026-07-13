from collections.abc import AsyncGenerator
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt.exceptions import InvalidTokenError
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession as SAAsyncSession
from sqlmodel import select

from app.auth.models import User
from app.auth.schemas import TokenPayload
from app.api_tokens.service import get_user_by_api_token
from app.core import security
from app.core.config import settings
from app.core.db import get_async_session
from app.features.service import get_assignable_permission_keys
from app.roles.models import Role, UserProfile

reusable_oauth2 = HTTPBearer(auto_error=False)

TokenDep = Annotated[
    HTTPAuthorizationCredentials | None,
    Depends(reusable_oauth2),
]


# ── Async dependencies ─────────────────────────────────────────────────

AsyncSessionDep = Annotated[SAAsyncSession, Depends(get_async_session)]


async def get_current_user_async(
    request: Request,
    session: AsyncSessionDep,
    token: TokenDep,
) -> User:
    request.state.api_token_permission_keys = None
    if token is None or not token.credentials:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Could not validate credentials",
        )
    bearer_token = token.credentials
    try:
        payload = jwt.decode(
            bearer_token, settings.jwt_secret, algorithms=[security.ALGORITHM]
        )
        token_data = TokenPayload(**payload)
        user = await session.get(User, int(token_data.sub))
    except (InvalidTokenError, ValidationError, ValueError, TypeError):
        token_auth = await get_user_by_api_token(session, bearer_token)
        if not token_auth:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Could not validate credentials",
            )
        user, token_permissions = token_auth
        request.state.api_token_permission_keys = set(token_permissions)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    return user


CurrentUserAsync = Annotated[User, Depends(get_current_user_async)]


def has_permission_async(permission_key: str):
    async def _check(
        request: Request,
        current_user: CurrentUserAsync,
        session: AsyncSessionDep,
    ) -> User:
        token_permission_keys = getattr(request.state, "api_token_permission_keys", None)
        if token_permission_keys is not None and permission_key not in token_permission_keys:
            raise HTTPException(
                status_code=403, detail=f"Missing token permission: {permission_key}"
            )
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
    request: Request,
    current_user: CurrentUserAsync,
    session: AsyncSessionDep,
) -> dict:
    assignable_keys = await get_assignable_permission_keys(session)
    token_permission_keys = getattr(request.state, "api_token_permission_keys", None)
    if current_user.is_superuser:
        permissions = {k: True for k in assignable_keys}
        if token_permission_keys is not None:
            return {k: True for k in assignable_keys if k in token_permission_keys}
        return permissions
    result = await session.execute(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )
    profile = result.scalars().first()
    if profile and profile.role_id:
        role = await session.get(Role, profile.role_id)
        if role:
            permissions = role.permissions
            if token_permission_keys is not None:
                return {
                    key: True
                    for key, value in (permissions or {}).items()
                    if value and key in token_permission_keys
                }
            return permissions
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
