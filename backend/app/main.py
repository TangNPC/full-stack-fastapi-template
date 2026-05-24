from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.routing import APIRoute
from starlette.middleware.cors import CORSMiddleware

from app.api.main import api_router
from app.core.config import settings
from app.ws.router import manager, router as ws_router


def custom_generate_unique_id(route: APIRoute) -> str:
    if route.tags:
        return f"{route.tags[0]}-{route.name}"
    return route.name


@asynccontextmanager
async def lifespan(app: FastAPI):
    await manager.startup()
    yield
    await manager.shutdown()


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

app.include_router(ws_router, prefix=settings.API_V1_STR)
