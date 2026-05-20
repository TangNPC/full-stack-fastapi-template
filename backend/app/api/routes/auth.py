from datetime import timedelta

from fastapi import APIRouter, HTTPException, status
from sqlmodel import select

from app.api.deps import (
    SessionDep, CurrentUser, get_user_permissions, get_user_role_name,
)
from app.core import security
from app.core.config import settings
from sqlmodel import SQLModel

from app.models import (
    User, UserCreate, UserPublic, ChangePasswordIn,
    Token, Message, UserPermissionsOut,
    UserProfile, Role,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserPublic)
def register(session: SessionDep, data: UserCreate):
    existing = session.exec(
        select(User).where(User.username == data.username)
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="用户名已存在")
    user = User(
        username=data.username,
        email=data.email,
        hashed_password=security.get_password_hash(data.password),
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    # auto-create profile
    profile = UserProfile(user_id=user.id)
    session.add(profile)
    session.commit()
    return user


class LoginIn(SQLModel):
    username: str
    password: str


@router.post("/login", response_model=Token)
def login(
    session: SessionDep,
    data: LoginIn,
):
    user = session.exec(
        select(User).where(User.username == data.username)
    ).first()
    if not user:
        raise HTTPException(status_code=400, detail="用户名或密码错误")
    if not security.verify_password(data.password, user.hashed_password):
        raise HTTPException(status_code=400, detail="用户名或密码错误")
    if not user.is_active:
        raise HTTPException(status_code=400, detail="账户已被禁用")

    access_token = security.create_access_token(
        subject=str(user.id),
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    )
    refresh_token = security.create_access_token(
        subject=str(user.id),
        expires_delta=timedelta(days=30),
    )
    return Token(access_token=access_token, refresh_token=refresh_token)


@router.post("/refresh", response_model=Token)
def refresh_token(session: SessionDep, refresh: str = ""):
    import jwt
    from jwt.exceptions import InvalidTokenError
    try:
        payload = jwt.decode(refresh, settings.SECRET_KEY, algorithms=[security.ALGORITHM])
        user_id = int(payload.get("sub"))
    except (InvalidTokenError, ValueError, TypeError):
        raise HTTPException(status_code=401, detail="Invalid refresh token")
    user = session.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="Invalid user")
    access_token = security.create_access_token(subject=str(user.id))
    refresh_token = security.create_access_token(
        subject=str(user.id), expires_delta=timedelta(days=30)
    )
    return Token(access_token=access_token, refresh_token=refresh_token)


@router.get("/profile", response_model=UserPermissionsOut)
def get_profile(current_user: CurrentUser, session: SessionDep):
    permissions = get_user_permissions(current_user, session)
    role_name = get_user_role_name(current_user, session)
    return UserPermissionsOut(
        id=current_user.id,
        username=current_user.username,
        email=current_user.email,
        first_name=current_user.first_name or "",
        last_name=current_user.last_name or "",
        date_joined=current_user.date_joined,
        role_name=role_name,
        permissions=permissions,
    )


@router.patch("/profile", response_model=UserPublic)
def update_profile(current_user: CurrentUser, session: SessionDep, username: str | None = None, email: str | None = None, first_name: str | None = None, last_name: str | None = None):
    if username:
        current_user.username = username
    if email:
        current_user.email = email
    if first_name is not None:
        current_user.first_name = first_name
    if last_name is not None:
        current_user.last_name = last_name
    session.add(current_user)
    session.commit()
    session.refresh(current_user)
    return current_user


@router.post("/change-password", response_model=Message)
def change_password(current_user: CurrentUser, session: SessionDep, data: ChangePasswordIn):
    if not security.verify_password(data.old_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="原密码错误")
    if data.new_password != data.new_password2:
        raise HTTPException(status_code=400, detail="两次密码不一致")
    current_user.hashed_password = security.get_password_hash(data.new_password)
    session.add(current_user)
    session.commit()
    return Message(message="密码修改成功")


@router.get("/permissions", response_model=UserPermissionsOut)
def get_permissions(current_user: CurrentUser, session: SessionDep):
    permissions = get_user_permissions(current_user, session)
    role_name = get_user_role_name(current_user, session)
    return UserPermissionsOut(
        id=current_user.id,
        username=current_user.username,
        email=current_user.email,
        first_name=current_user.first_name or "",
        last_name=current_user.last_name or "",
        date_joined=current_user.date_joined,
        role_name=role_name,
        permissions=permissions,
    )


@router.delete("/profile", response_model=Message)
def delete_profile(current_user: CurrentUser, session: SessionDep):
    from app.models import UserProfile
    # Delete associated profile first to avoid FK issues with SQLite
    profile = session.exec(select(UserProfile).where(UserProfile.user_id == current_user.id)).first()
    if profile:
        session.delete(profile)
        session.flush()
    session.delete(current_user)
    session.commit()
    return Message(message="账户已删除")
