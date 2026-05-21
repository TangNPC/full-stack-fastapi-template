from typing import Annotated

from fastapi import Depends, HTTPException

from app.api.deps import AsyncSessionDep
from app.apps.models import App


async def valid_app_id(app_id: int, session: AsyncSessionDep) -> App:
    app = await session.get(App, app_id)
    if not app:
        raise HTTPException(status_code=404, detail="App not found")
    return app


AppById = Annotated[App, Depends(valid_app_id)]
