from typing import Annotated

from fastapi import Depends, HTTPException

from app.api.deps import AsyncSessionDep
from app.yd_accounts.models import YDAccount


async def valid_account_id(account_id: int, session: AsyncSessionDep) -> YDAccount:
    account = await session.get(YDAccount, account_id)
    if not account:
        raise HTTPException(status_code=404, detail="账号不存在")
    return account


AccountById = Annotated[YDAccount, Depends(valid_account_id)]
