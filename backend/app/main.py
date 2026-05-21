from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.routing import APIRoute
from starlette.middleware.cors import CORSMiddleware

from app.api.main import api_router
from app.core.config import settings


def custom_generate_unique_id(route: APIRoute) -> str:
    if route.tags:
        return f"{route.tags[0]}-{route.name}"
    return route.name


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: init DB, seed superuser
    from app.core.db import engine
    from sqlmodel import Session, select
    from app.core import security
    from app.auth.models import User
    from app.roles.models import UserProfile, Role, FEATURE_PERMISSIONS

    with Session(engine) as session:
        from sqlmodel import SQLModel
        SQLModel.metadata.create_all(engine)
        # Seed default role
        role = session.exec(select(Role).where(Role.name == "管理员")).first()
        if not role:
            role = Role(
                name="管理员",
                description="系统默认管理员角色，拥有所有功能权限",
                is_system=True,
                permissions={k: True for k in FEATURE_PERMISSIONS},
            )
            session.add(role)
            session.commit()
            session.refresh(role)

        # Seed superuser
        user = session.exec(
            select(User).where(User.username == settings.FIRST_SUPERUSER)
        ).first()
        if not user:
            user = User(
                username=settings.FIRST_SUPERUSER,
                email="admin@xbot.local",
                hashed_password=security.get_password_hash(settings.FIRST_SUPERUSER_PASSWORD),
                is_superuser=True,
                is_staff=True,
            )
            session.add(user)
            session.commit()
            session.refresh(user)
            profile = UserProfile(user_id=user.id, role_id=role.id)
            session.add(profile)
            session.commit()

    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=(
        None
        if settings.ENVIRONMENT == "production" and settings.HIDE_API_DOCS
        else f"{settings.API_V1_STR}/openapi.json"
    ),
    docs_url=(
        None
        if settings.ENVIRONMENT == "production" and settings.HIDE_API_DOCS
        else "/docs"
    ),
    redoc_url=(
        None
        if settings.ENVIRONMENT == "production" and settings.HIDE_API_DOCS
        else "/redoc"
    ),
    generate_unique_id_function=custom_generate_unique_id,
    lifespan=lifespan,
)

if settings.all_cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.all_cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

app.include_router(api_router, prefix=settings.API_V1_STR)

# WebSocket + terminal REST endpoints at root level (matching old Fastify paths)
from app.ws.router import router as ws_router
app.include_router(ws_router)
