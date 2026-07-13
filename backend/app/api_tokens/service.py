from datetime import timedelta
import hashlib
import secrets

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.api_tokens.models import ApiToken
from app.api_tokens.schemas import (
    ApiTokenCreate,
    ApiTokenCreateResult,
    ApiTokenPublic,
)
from app.auth.models import User
from app.core.time import ensure_app_timezone, now_in_app_timezone
from app.features.service import get_assignable_permission_keys


def hash_api_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_api_token_value() -> str:
    return f"pt_{secrets.token_urlsafe(32)}"


def _to_public(item: ApiToken) -> ApiTokenPublic:
    return ApiTokenPublic(
        id=item.id,
        name=item.name,
        token_prefix=item.token_prefix,
        permissions=item.permissions or {},
        description=item.description,
        expires_at=ensure_app_timezone(item.expires_at),
        last_used_at=ensure_app_timezone(item.last_used_at),
        revoked_at=ensure_app_timezone(item.revoked_at),
        created_at=ensure_app_timezone(item.created_at),
        updated_at=ensure_app_timezone(item.updated_at),
    )


async def list_api_tokens(session: AsyncSession, user: User) -> list[ApiTokenPublic]:
    result = await session.execute(
        select(ApiToken)
        .where(ApiToken.user_id == user.id)
        .order_by(ApiToken.created_at.desc())
    )
    return [_to_public(item) for item in result.scalars().all()]


async def create_api_token(
    session: AsyncSession,
    user: User,
    data: ApiTokenCreate,
) -> ApiTokenCreateResult:
    requested_permissions = {
        key: bool(value) for key, value in (data.permissions or {}).items() if value
    }
    if not requested_permissions:
        raise HTTPException(status_code=400, detail="请至少勾选一个令牌权限")

    allowed_permissions = await _get_user_available_permissions(session, user)
    assignable_permissions = await get_assignable_permission_keys(session)
    invalid_permissions = [
        key for key in requested_permissions
        if key not in assignable_permissions or not allowed_permissions.get(key, False)
    ]
    if invalid_permissions:
        raise HTTPException(
            status_code=400,
            detail=f"存在越权权限: {', '.join(sorted(invalid_permissions))}",
        )

    expires_at = None
    if data.expires_in_days is not None:
        if data.expires_in_days < 1:
            raise HTTPException(status_code=400, detail="有效期天数必须大于 0")
        expires_at = now_in_app_timezone() + timedelta(days=data.expires_in_days)

    token = generate_api_token_value()
    item = ApiToken(
        user_id=user.id,
        name=data.name.strip(),
        token_prefix=token[:12],
        hashed_token=hash_api_token(token),
        permissions=requested_permissions,
        description=data.description,
        expires_at=expires_at,
    )
    session.add(item)
    await session.commit()
    await session.refresh(item)
    return ApiTokenCreateResult(token=token, item=_to_public(item))


async def revoke_api_token(session: AsyncSession, user: User, token_id: int) -> ApiTokenPublic:
    item = await session.get(ApiToken, token_id)
    if not item or item.user_id != user.id:
        raise HTTPException(status_code=404, detail="API 令牌不存在")
    if item.revoked_at is None:
        item.revoked_at = now_in_app_timezone()
        session.add(item)
        await session.commit()
        await session.refresh(item)
    return _to_public(item)


async def get_token_permissions(
    session: AsyncSession,
    user: User,
    item: ApiToken,
) -> dict[str, bool]:
    allowed_permissions = await _get_user_available_permissions(session, user)
    return {
        key: True
        for key, value in (item.permissions or {}).items()
        if value and allowed_permissions.get(key, False)
    }


async def get_user_by_api_token(
    session: AsyncSession,
    token: str,
) -> tuple[User, dict[str, bool]] | None:
    token_hash = hash_api_token(token)
    result = await session.execute(
        select(ApiToken).where(ApiToken.hashed_token == token_hash)
    )
    item = result.scalars().first()
    if not item or item.revoked_at is not None:
        return None
    now = now_in_app_timezone()
    expires_at = ensure_app_timezone(item.expires_at)
    if expires_at and expires_at <= now:
        return None
    user = await session.get(User, item.user_id)
    if not user or not user.is_active:
        return None
    permissions = await get_token_permissions(session, user, item)
    if not permissions:
        return None
    item.last_used_at = now
    session.add(item)
    await session.commit()
    return user, permissions


async def _get_user_available_permissions(
    session: AsyncSession,
    user: User,
) -> dict[str, bool]:
    assignable_permissions = await get_assignable_permission_keys(session)
    if user.is_superuser:
        return {key: True for key in assignable_permissions}

    from app.roles.models import UserProfile
    from app.roles.models import Role

    result = await session.execute(
        select(UserProfile).where(UserProfile.user_id == user.id)
    )
    profile = result.scalars().first()
    if profile and profile.role_id:
        role = await session.get(Role, profile.role_id)
        if role:
            return {
                key: True
                for key, value in (role.permissions or {}).items()
                if value and key in assignable_permissions
            }
    return {}
