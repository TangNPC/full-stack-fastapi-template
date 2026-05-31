from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.auth.models import User
from app.core.config import settings
from app.core.security import get_password_hash
from app.login_records.models import LoginRecord
from tests.utils.utils import random_email, random_lower_string


def test_auth_login_returns_tokens(client: TestClient) -> None:
    response = client.post(
        f"{settings.API_V1_STR}/auth/login",
        json={
            "username": settings.FIRST_SUPERUSER,
            "password": settings.FIRST_SUPERUSER_PASSWORD,
        },
    )

    tokens = response.json()

    assert response.status_code == 200
    assert tokens["access_token"]
    assert tokens["refresh_token"]
    assert tokens["token_type"] == "bearer"


def test_auth_login_rejects_incorrect_password(client: TestClient) -> None:
    response = client.post(
        f"{settings.API_V1_STR}/auth/login",
        json={
            "username": settings.FIRST_SUPERUSER,
            "password": "incorrect",
        },
    )

    assert response.status_code == 400


def test_auth_login_creates_login_record(client: TestClient, db: Session) -> None:
    username = random_lower_string()
    password = random_lower_string()

    user = User(
        username=username,
        email=random_email(),
        hashed_password=get_password_hash(password),
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    response = client.post(
        f"{settings.API_V1_STR}/auth/login",
        json={"username": username, "password": password},
        headers={"User-Agent": "pytest-login-agent"},
    )

    assert response.status_code == 200

    record = db.exec(
        select(LoginRecord)
        .where(LoginRecord.user_id == user.id)
        .order_by(LoginRecord.id.desc())
    ).first()

    assert record is not None
    assert record.username == username
    assert record.user_agent == "pytest-login-agent"
