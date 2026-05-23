from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.auth.models import User
from app.core import security
from app.core.config import settings
from tests.utils.utils import random_email, random_lower_string


def user_authentication_headers(
    *, client: TestClient, username: str, password: str,
) -> dict[str, str]:
    data = {"username": username, "password": password}
    response = client.post(f"{settings.API_V1_STR}/auth/login", json=data)
    tokens = response.json()
    auth_token = tokens["access_token"]
    return {"Authorization": f"Bearer {auth_token}"}


def create_random_user(db: Session) -> User:
    username = random_lower_string()
    password = random_lower_string()
    user = User(
        username=username,
        email=random_email(),
        hashed_password=security.get_password_hash(password),
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authentication_token_from_email(
    *, client: TestClient, email: str, db: Session,
) -> dict[str, str]:
    password = random_lower_string()
    user = db.exec(select(User).where(User.email == email)).first()
    if not user:
        username = email.split("@")[0]
        user = User(
            username=username,
            email=email,
            hashed_password=security.get_password_hash(password),
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    else:
        user.hashed_password = security.get_password_hash(password)
        db.add(user)
        db.commit()
        db.refresh(user)

    return user_authentication_headers(
        client=client,
        username=user.username,
        password=password,
    )
