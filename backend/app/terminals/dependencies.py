from typing import Annotated

from fastapi import Depends, HTTPException

from app.api.deps import AsyncSessionDep
from app.terminals.exceptions import TokenNotFound
from app.terminals.models import TerminalToken


async def valid_token_id(token_id: int, session: AsyncSessionDep) -> TerminalToken:
    token = await session.get(TerminalToken, token_id)
    if not token:
        raise HTTPException(status_code=404, detail="令牌不存在")
    return token


TokenById = Annotated[TerminalToken, Depends(valid_token_id)]
