from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core.config import settings
from app.core.security import get_password_hash
from app.models import User
from tests.utils.utils import random_email, random_lower_string


def test_list_login_records_requires_permission(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
) -> None:
    response = client.get(
        f"{settings.API_V1_STR}/login-records",
        headers=normal_user_token_headers,
    )
    assert response.status_code == 403


def test_list_login_records_returns_latest_first(
    client: TestClient,
    superuser_token_headers: dict[str, str],
    db: Session,
) -> None:
    password = random_lower_string()
    first_user = User(
        username=random_lower_string(),
        email=random_email(),
        hashed_password=get_password_hash(password),
        is_active=True,
    )
    second_user = User(
        username=random_lower_string(),
        email=random_email(),
        hashed_password=get_password_hash(password),
        is_active=True,
    )
    db.add(first_user)
    db.add(second_user)
    db.commit()
    db.refresh(first_user)
    db.refresh(second_user)

    first_login = client.post(
        f"{settings.API_V1_STR}/auth/login",
        json={"username": first_user.username, "password": password},
        headers={"User-Agent": "agent-one"},
    )
    second_login = client.post(
        f"{settings.API_V1_STR}/auth/login",
        json={"username": second_user.username, "password": password},
        headers={"User-Agent": "agent-two"},
    )
    assert first_login.status_code == 200
    assert second_login.status_code == 200

    response = client.get(
        f"{settings.API_V1_STR}/login-records",
        headers=superuser_token_headers,
    )
    assert response.status_code == 200

    records = response.json()
    assert len(records) >= 2
    assert records[0]["username"] == second_user.username
    assert records[1]["username"] == first_user.username
