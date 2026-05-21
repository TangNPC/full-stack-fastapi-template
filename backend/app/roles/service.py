from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import func, select

from app.roles.exceptions import RoleNotFound, RoleIsSystemError
from app.roles.models import FEATURE_PERMISSIONS, Role, UserProfile
from app.roles.schemas import RolePublic, RoleCreate, RoleUpdate


async def _to_public(r: Role, session: AsyncSession) -> RolePublic:
    result = await session.execute(
        select(func.count()).select_from(UserProfile).where(
            UserProfile.role_id == r.id,
        )
    )
    users_count = result.scalar_one()
    return RolePublic(
        id=r.id, name=r.name, description=r.description, is_system=r.is_system,
        permissions=r.permissions, users_count=users_count,
        created_at=r.created_at, updated_at=r.updated_at,
    )


async def list_roles(session: AsyncSession) -> list[RolePublic]:
    result = await session.execute(select(Role).order_by(Role.created_at.desc()))
    return [await _to_public(r, session) for r in result.scalars().all()]


async def get_role(session: AsyncSession, role_id: int) -> RolePublic:
    r = await session.get(Role, role_id)
    if not r:
        raise RoleNotFound()
    return await _to_public(r, session)


def _validate_permissions(permissions: dict) -> None:
    allowed = set(FEATURE_PERMISSIONS.keys())
    for key in permissions:
        if key not in allowed:
            raise ValueError(f"未知权限: {key}")


async def create_role(
    session: AsyncSession, data: RoleCreate,
) -> RolePublic:
    _validate_permissions(data.permissions)
    r = Role(
        name=data.name, description=data.description,
        permissions=data.permissions,
    )
    session.add(r)
    await session.commit()
    await session.refresh(r)
    return await _to_public(r, session)


async def update_role(
    session: AsyncSession, role_id: int, data: RoleUpdate,
) -> RolePublic:
    r = await session.get(Role, role_id)
    if not r:
        raise RoleNotFound()
    if data.permissions is not None:
        _validate_permissions(data.permissions)
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(r, k, v)
    session.add(r)
    await session.commit()
    await session.refresh(r)
    return await _to_public(r, session)


async def delete_role(session: AsyncSession, role_id: int) -> None:
    r = await session.get(Role, role_id)
    if not r:
        raise RoleNotFound()
    if r.is_system:
        raise RoleIsSystemError()
    await session.delete(r)
    await session.commit()
