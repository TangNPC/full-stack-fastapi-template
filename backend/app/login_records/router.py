from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import AsyncSessionDep, CurrentUserAsync, has_permission
from app.login_records import service
from app.login_records.schemas import LoginRecordPublic

router = APIRouter(prefix="/login-records", tags=["login-records"])
UserManagementPermission = Annotated[
    object, Depends(has_permission("user_management"))
]


@router.get("", response_model=list[LoginRecordPublic])
async def list_login_records(
    session: AsyncSessionDep,
    _: UserManagementPermission,
    current_user: CurrentUserAsync,
    skip: int = 0,
    limit: int = 100,
):
    return await service.list_login_records(session, skip=skip, limit=limit)
