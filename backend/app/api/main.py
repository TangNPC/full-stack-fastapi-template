from fastapi import APIRouter

from app.apps.router import router as apps_router
from app.auth.router import router as auth_router
from app.auth.users_router import router as users_router
from app.dashboard.router import router as dashboard_router
from app.login_records.router import router as login_records_router
from app.roles.router import router as roles_router
from app.system_settings.router import router as system_settings_router
from app.terminals.router import router as terminals_router
from app.api.routes.utils import router as utils_router
from app.winrobot.router import router as winrobot_router
from app.work_queues.router import router as work_queues_router
from app.yd_accounts.router import router as yd_accounts_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(login_records_router)
api_router.include_router(roles_router)
api_router.include_router(system_settings_router)
api_router.include_router(apps_router)
api_router.include_router(terminals_router)
api_router.include_router(yd_accounts_router)
api_router.include_router(work_queues_router)
api_router.include_router(dashboard_router)
api_router.include_router(winrobot_router)
api_router.include_router(utils_router)
