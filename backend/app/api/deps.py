from collections.abc import AsyncGenerator, Generator
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession as SAAsyncSession
from sqlmodel import Session, select

from app.auth.models import User
from app.auth.schemas import TokenPayload
from app.core import security
from app.core.config import settings
from app.core.db import engine, get_async_session
from app.roles.models import FEATURE_PERMISSIONS, Role, UserProfile

reusable_oauth2 = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_STR}/auth/login"
)


# ── Sync dependencies (legacy, migrate to async) ──────────────────────

def get_session() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]
TokenDep = Annotated[str, Depends(reusable_oauth2)]


def get_current_user(session: SessionDep, token: TokenDep) -> User:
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
    user = session.get(User, int(token_data.sub))
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_current_active_superuser(current_user: CurrentUser) -> User:
    if not current_user.is_superuser and not current_user.is_staff:
        raise HTTPException(
            status_code=403, detail="The user doesn't have enough privileges"
        )
    return current_user


def has_permission(permission_key: str):
    def _check(current_user: CurrentUser, session: SessionDep) -> User:
        if current_user.is_superuser or current_user.is_staff:
            return current_user
        profile = session.exec(
            select(UserProfile).where(UserProfile.user_id == current_user.id)
        ).first()
        if not profile or not profile.role_id:
            raise HTTPException(status_code=403, detail="No role assigned")
        role = session.get(Role, profile.role_id)
        if not role or not role.permissions.get(permission_key, False):
            raise HTTPException(
                status_code=403, detail=f"Missing permission: {permission_key}"
            )
        return current_user

    return _check


def get_user_permissions(current_user: CurrentUser, session: SessionDep) -> dict:
    if current_user.is_superuser or current_user.is_staff:
        return {k: True for k in FEATURE_PERMISSIONS}
    profile = session.exec(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    ).first()
    if profile and profile.role_id:
        role = session.get(Role, profile.role_id)
        if role:
            return role.permissions
    return {}


def get_user_role_name(current_user: CurrentUser, session: SessionDep) -> str | None:
    if current_user.is_superuser:
        return "超级管理员"
    if current_user.is_staff:
        return "管理员"
    profile = session.exec(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    ).first()
    if profile and profile.role_id:
        role = session.get(Role, profile.role_id)
        if role:
            return role.name
    return None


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
        if current_user.is_superuser or current_user.is_staff:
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
    if current_user.is_superuser or current_user.is_staff:
        return {k: True for k in FEATURE_PERMISSIONS}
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
    if current_user.is_staff:
        return "管理员"
    result = await session.execute(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )
    profile = result.scalars().first()
    if profile and profile.role_id:
        role = await session.get(Role, profile.role_id)
        if role:
            return role.name
    return None
