from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.auth.models import User
from app.login_records.models import LoginRecord
from app.login_records.schemas import LoginRecordPublic


def _to_public(record: LoginRecord) -> LoginRecordPublic:
    return LoginRecordPublic(
        id=record.id,
        user_id=record.user_id,
        username=record.username,
        ip_address=record.ip_address,
        user_agent=record.user_agent,
        logged_in_at=record.logged_in_at,
    )


async def create_login_record(
    session: AsyncSession,
    user: User,
    ip_address: str = "",
    user_agent: str = "",
) -> None:
    session.add(
        LoginRecord(
            user_id=user.id,
            username=user.username,
            ip_address=ip_address,
            user_agent=user_agent,
        )
    )
    await session.commit()


async def list_login_records(
    session: AsyncSession,
    skip: int = 0,
    limit: int = 100,
) -> list[LoginRecordPublic]:
    result = await session.execute(
        select(LoginRecord)
        .order_by(LoginRecord.logged_in_at.desc(), LoginRecord.id.desc())
        .offset(skip)
        .limit(limit)
    )
    return [_to_public(record) for record in result.scalars().all()]
