from sqlalchemy import MetaData
from sqlalchemy.ext.asyncio import AsyncSession as SAAsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlmodel import Session, SQLModel, create_engine, select

from app.core.config import settings

POSTGRES_INDEXES_NAMING_CONVENTION = {
    "ix": "%(column_0_label)s_idx",
    "uq": "%(table_name)s_%(column_0_name)s_key",
    "ck": "%(table_name)s_%(constraint_name)s_check",
    "fk": "%(table_name)s_%(column_0_name)s_fkey",
    "pk": "%(table_name)s_pkey",
}
metadata = MetaData(naming_convention=POSTGRES_INDEXES_NAMING_CONVENTION)

# Synchronous engine (for existing sync deps, migrations, etc.)
engine = create_engine(
    str(settings.DATABASE_URL),
    pool_pre_ping=True,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
)

# Async engine (for async routes)
_async_url = str(settings.DATABASE_URL)
if _async_url.startswith("sqlite"):
    _async_url = _async_url.replace("sqlite://", "sqlite+aiosqlite://", 1)
elif _async_url.startswith("postgresql"):
    _async_url = _async_url.replace("postgresql://", "postgresql+asyncpg://", 1)
elif _async_url.startswith("mysql"):
    _async_url = _async_url.replace("mysql://", "mysql+asyncmy://", 1)

async_engine = create_async_engine(_async_url, pool_pre_ping=True)

AsyncSessionLocal = sessionmaker(
    async_engine, class_=SAAsyncSession, expire_on_commit=False
)


def get_session():
    with Session(engine) as session:
        yield session


async def get_async_session():
    async with AsyncSessionLocal() as session:
        yield session


def init_db(session: Session) -> None:
    from app.auth.models import User
    from app.core import security
    from app.features.service import (
        build_full_permissions,
        ensure_default_features_sync,
        get_assignable_permission_keys_sync,
    )
    from app.roles.models import Role, UserProfile

    SQLModel.metadata.create_all(engine)
    ensure_default_features_sync(session)
    assignable_permissions = build_full_permissions(
        get_assignable_permission_keys_sync(session)
    )

    role = session.exec(select(Role).where(Role.name == "管理员")).first()
    if not role:
        role = Role(
            name="管理员",
            description="系统默认管理员角色，拥有所有功能权限",
            is_system=True,
            permissions=assignable_permissions,
        )
        session.add(role)
        session.commit()
        session.refresh(role)
    elif role.permissions != assignable_permissions:
        role.permissions = assignable_permissions
        session.add(role)
        session.commit()
        session.refresh(role)

    user = session.exec(
        select(User).where(User.username == settings.FIRST_SUPERUSER)
    ).first()
    if not user:
        user = User(
            username=settings.FIRST_SUPERUSER,
            email="admin@example.com",
            hashed_password=security.get_password_hash(
                settings.FIRST_SUPERUSER_PASSWORD
            ),
            is_superuser=True,
            is_staff=True,
        )
        session.add(user)
        session.commit()
        session.refresh(user)

    profile = session.exec(
        select(UserProfile).where(UserProfile.user_id == user.id)
    ).first()
    if not profile:
        session.add(UserProfile(user_id=user.id, role_id=role.id))
        session.commit()
