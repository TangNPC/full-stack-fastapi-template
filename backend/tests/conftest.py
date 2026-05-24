from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete

from app.core.db import engine, get_async_session, init_db
from app.main import app
from app.models import LoginRecord, User, WorkQueue, WorkQueueItem
from tests.utils.user import authentication_token_from_email
from tests.utils.utils import get_superuser_token_headers


class AsyncSessionAdapter:
    def __init__(self, session: Session):
        self._session = session

    def add(self, instance):
        self._session.add(instance)

    async def execute(self, statement):
        return self._session.execute(statement)

    async def get(self, model, identity):
        return self._session.get(model, identity)

    async def commit(self):
        self._session.commit()

    async def refresh(self, instance):
        self._session.refresh(instance)

    async def delete(self, instance):
        self._session.delete(instance)

    async def flush(self):
        self._session.flush()


@pytest.fixture(scope="session", autouse=True)
def setup_db() -> Generator[None, None, None]:
    with Session(engine) as session:
        init_db(session)
    yield
    with Session(engine) as session:
        session.execute(delete(LoginRecord))
        session.execute(delete(WorkQueueItem))
        session.execute(delete(WorkQueue))
        session.execute(delete(User).where(User.username != "admin"))
        session.commit()


@pytest.fixture
def db() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    def override_get_async_session():
        with Session(engine) as session:
            yield AsyncSessionAdapter(session)

    app.dependency_overrides[get_async_session] = override_get_async_session
    client = TestClient(app)
    try:
        yield client
    finally:
        client.close()
        app.dependency_overrides.pop(get_async_session, None)


@pytest.fixture
def superuser_token_headers(client: TestClient) -> dict[str, str]:
    return get_superuser_token_headers(client)


@pytest.fixture
def normal_user_token_headers(client: TestClient, db: Session) -> dict[str, str]:
    return authentication_token_from_email(
        client=client,
        email="test@example.com",
        db=db,
    )
