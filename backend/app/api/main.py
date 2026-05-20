from fastapi import APIRouter

from app.api.routes import (
    auth, platforms, shops, apps, executions,
    yd_accounts, terminals, roles, users,
    work_queues, dashboard, winrobot,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(platforms.router)
api_router.include_router(shops.router)
api_router.include_router(apps.router)
api_router.include_router(executions.router)
api_router.include_router(yd_accounts.router)
api_router.include_router(terminals.router)
api_router.include_router(roles.router)
api_router.include_router(users.router)
api_router.include_router(work_queues.router)
api_router.include_router(dashboard.router)
api_router.include_router(winrobot.router)
