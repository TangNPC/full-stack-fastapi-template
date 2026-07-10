from fastapi import APIRouter

from app.api.deps import AsyncSessionDep, CurrentUserAsync
from app.features import service
from app.features.schemas import FeatureNodePublic

router = APIRouter(prefix="/features", tags=["features"])


@router.get("/tree", response_model=list[FeatureNodePublic])
async def get_feature_tree(
    session: AsyncSessionDep,
    current_user: CurrentUserAsync,
):
    return await service.get_feature_tree(session)
