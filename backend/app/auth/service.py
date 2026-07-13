from datetime import timedelta

import jwt
from fastapi import HTTPException, Request
from jwt.exceptions import InvalidTokenError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.auth.models import User
from app.auth.schemas import (
    UserCreate, UserPublic, UserUpdate, UserWithRoleOut,
    ChangePasswordIn, Token, LoginIn, Message, UserPermissionsOut,
)
from app.core import security
from app.core.config import settings
from app.features.service import get_assignable_permission_keys, get_default_route_for_permissions
from app.login_records.service import create_login_record
from app.roles.models import Role, UserProfile


async def register(session: AsyncSession, data: UserCreate) -> UserPublic:
    result = await session.execute(
        select(User).where(User.username == data.username)
    )
    if result.scalars().first():
        raise HTTPException(status_code=400, detail="用户名已存在")
    user = User(
        username=data.username,
        email=data.email,
        hashed_password=security.get_password_hash(data.password),
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)
    profile = UserProfile(user_id=user.id)
    session.add(profile)
    await session.commit()
    return user  # type: ignore[return-value]


def _get_request_ip(request: Request) -> str:
    forwarded_for = request.headers.get("x-forwarded-for", "").strip()
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return ""


async def login(session: AsyncSession, data: LoginIn, request: Request) -> Token:
    result = await session.execute(
        select(User).where(User.username == data.username)
    )
    user = result.scalars().first()
    if not user:
        raise HTTPException(status_code=400, detail="用户名或密码错误")
    if not security.verify_password(data.password, user.hashed_password):
        raise HTTPException(status_code=400, detail="用户名或密码错误")
    if not user.is_active:
        raise HTTPException(status_code=400, detail="账户已被禁用")

    access_token = security.create_access_token(
        subject=str(user.id),
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    )
    refresh_token = security.create_access_token(
        subject=str(user.id), expires_delta=timedelta(days=30),
    )
    await create_login_record(
        session,
        user,
        ip_address=_get_request_ip(request),
        user_agent=request.headers.get("user-agent", ""),
    )
    return Token(access_token=access_token, refresh_token=refresh_token)


async def refresh_token(session: AsyncSession, refresh: str) -> Token:
    try:
        payload = jwt.decode(
            refresh, settings.jwt_secret, algorithms=[security.ALGORITHM],
        )
        user_id = int(payload.get("sub"))
    except (InvalidTokenError, ValueError, TypeError):
        raise HTTPException(status_code=401, detail="Invalid refresh token")
    user = await session.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="Invalid user")
    access_token = security.create_access_token(subject=str(user.id))
    refresh_token_new = security.create_access_token(
        subject=str(user.id), expires_delta=timedelta(days=30),
    )
    return Token(access_token=access_token, refresh_token=refresh_token_new)


async def get_profile(
    user: User,
    session: AsyncSession,
    request: Request | None = None,
) -> UserPermissionsOut:
    permissions = await _get_user_permissions(user, session, request=request)
    role_name = await _get_user_role_name(user, session)
    default_route = await get_default_route_for_permissions(session, permissions)
    return UserPermissionsOut(
        id=user.id, username=user.username, email=user.email,
        first_name=user.first_name or "", last_name=user.last_name or "",
        date_joined=user.date_joined,
        role_name=role_name, permissions=permissions, default_route=default_route,
    )


async def update_profile(
    user: User, session: AsyncSession,
    username: str | None = None, email: str | None = None,
    first_name: str | None = None, last_name: str | None = None,
) -> UserPublic:
    if username:
        user.username = username
    if email:
        user.email = email
    if first_name is not None:
        user.first_name = first_name
    if last_name is not None:
        user.last_name = last_name
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user  # type: ignore[return-value]


async def change_password(
    user: User, session: AsyncSession, data: ChangePasswordIn,
) -> Message:
    if not security.verify_password(data.old_password, user.hashed_password):
        raise HTTPException(status_code=400, detail="原密码错误")
    if data.new_password != data.new_password2:
        raise HTTPException(status_code=400, detail="两次密码不一致")
    user.hashed_password = security.get_password_hash(data.new_password)
    session.add(user)
    await session.commit()
    return Message(message="密码修改成功")


async def get_permissions(
    user: User,
    session: AsyncSession,
    request: Request | None = None,
) -> UserPermissionsOut:
    return await get_profile(user, session, request=request)


async def delete_profile(user: User, session: AsyncSession) -> Message:
    result = await session.execute(
        select(UserProfile).where(UserProfile.user_id == user.id)
    )
    profile = result.scalars().first()
    if profile:
        await session.delete(profile)
        await session.flush()
    await session.delete(user)
    await session.commit()
    return Message(message="账户已删除")


# ── User management ─────────────────────────────────────────────────────

async def _to_user_with_role(u: User, session: AsyncSession) -> UserWithRoleOut:
    result = await session.execute(
        select(UserProfile).where(UserProfile.user_id == u.id)
    )
    profile = result.scalars().first()
    role_name, role_id = None, None
    if profile and profile.role_id:
        role = await session.get(Role, profile.role_id)
        if role:
            role_name, role_id = role.name, role.id
    return UserWithRoleOut(
        id=u.id, username=u.username, email=u.email or "",
        is_staff=u.is_staff, is_active=u.is_active,
        role_id=role_id, role_name=role_name, date_joined=u.date_joined,
    )


async def list_users(session: AsyncSession) -> list[UserWithRoleOut]:
    result = await session.execute(
        select(User).order_by(User.date_joined.desc())
    )
    return [await _to_user_with_role(u, session) for u in result.scalars().all()]


async def create_user(session: AsyncSession, data: UserCreate) -> UserWithRoleOut:
    result = await session.execute(
        select(User).where(User.username == data.username)
    )
    if result.scalars().first():
        raise HTTPException(status_code=400, detail="用户名已存在")
    user = User(
        username=data.username, email=data.email,
        hashed_password=security.get_password_hash(data.password),
        is_active=data.is_active,
        is_superuser=data.is_superuser,
        is_staff=data.is_staff,
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)
    profile = UserProfile(user_id=user.id)
    session.add(profile)
    await session.commit()
    return await _to_user_with_role(user, session)


async def update_user(
    session: AsyncSession, user_id: int, data: UserUpdate,
) -> UserWithRoleOut:
    u = await session.get(User, user_id)
    if not u:
        raise HTTPException(status_code=404, detail="用户不存在")
    if data.username is not None:
        u.username = data.username
    if data.email is not None:
        u.email = data.email
    if data.password is not None:
        u.hashed_password = security.get_password_hash(data.password)
    if data.is_active is not None:
        u.is_active = data.is_active
    if data.is_superuser is not None:
        u.is_superuser = data.is_superuser
    if data.is_staff is not None:
        u.is_staff = data.is_staff
    session.add(u)
    await session.commit()
    await session.refresh(u)
    return await _to_user_with_role(u, session)


async def delete_user(session: AsyncSession, user_id: int) -> Message:
    u = await session.get(User, user_id)
    if not u:
        raise HTTPException(status_code=404, detail="用户不存在")
    result = await session.execute(
        select(UserProfile).where(UserProfile.user_id == user_id)
    )
    profile = result.scalars().first()
    if profile:
        await session.delete(profile)
        await session.flush()
    await session.delete(u)
    await session.commit()
    return Message(message="用户已删除")


async def assign_role(
    session: AsyncSession, user_id: int, role_id: int | None,
) -> dict:
    u = await session.get(User, user_id)
    if not u:
        raise HTTPException(status_code=404, detail="用户不存在")
    result = await session.execute(
        select(UserProfile).where(UserProfile.user_id == user_id)
    )
    profile = result.scalars().first()
    if role_id is None:
        if profile:
            profile.role_id = None
            session.add(profile)
            await session.commit()
        return {"success": True}

    role = await session.get(Role, role_id)
    if not role:
        raise HTTPException(status_code=400, detail="角色不存在")
    if not profile:
        profile = UserProfile(user_id=user_id, role_id=role_id)
        session.add(profile)
    else:
        profile.role_id = role_id
        session.add(profile)
    await session.commit()
    return {"success": True}


# ── Helpers ─────────────────────────────────────────────────────────────

async def _get_user_permissions(
    user: User,
    session: AsyncSession,
    request: Request | None = None,
) -> dict:
    assignable_keys = await get_assignable_permission_keys(session)
    token_permission_keys = None
    if request is not None:
        token_permission_keys = getattr(request.state, "api_token_permission_keys", None)
    if user.is_superuser:
        permissions = {k: True for k in assignable_keys}
        if token_permission_keys is not None:
            return {k: True for k in assignable_keys if k in token_permission_keys}
        return permissions
    result = await session.execute(
        select(UserProfile).where(UserProfile.user_id == user.id)
    )
    profile = result.scalars().first()
    if profile and profile.role_id:
        role = await session.get(Role, profile.role_id)
        if role:
            if token_permission_keys is not None:
                return {
                    key: True
                    for key, value in (role.permissions or {}).items()
                    if value and key in token_permission_keys
                }
            return role.permissions
    return {}


async def _get_user_role_name(user: User, session: AsyncSession) -> str | None:
    if user.is_superuser:
        return "超级管理员"
    result = await session.execute(
        select(UserProfile).where(UserProfile.user_id == user.id)
    )
    profile = result.scalars().first()
    if profile and profile.role_id:
        role = await session.get(Role, profile.role_id)
        if role:
            return role.name
    return None
