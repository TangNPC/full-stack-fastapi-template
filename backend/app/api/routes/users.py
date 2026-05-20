from datetime import datetime as dt
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlmodel import select, func

from app.api.deps import SessionDep, CurrentUser
from app.core import security
from app.models import User, UserCreate, UserPublic, UserProfile, Role, AssignRoleIn, Message

router = APIRouter(prefix="/users", tags=["users"])


class UserWithRoleOut(BaseModel):
    id: int
    username: str
    email: str
    is_staff: bool
    is_active: bool
    role_id: int | None = None
    role_name: str | None = None
    date_joined: dt | None = None


class AssignRoleSuccess(BaseModel):
    success: bool = True


class UserUpdateIn(BaseModel):
    username: str | None = None
    email: str | None = None
    password: str | None = None
    is_active: bool | None = None
    is_superuser: bool | None = None
    is_staff: bool | None = None


def _to_user_with_role(u: User, session: SessionDep) -> UserWithRoleOut:
    profile = session.exec(
        select(UserProfile).where(UserProfile.user_id == u.id)
    ).first()
    role_name = None
    role_id = None
    if profile and profile.role_id:
        role = session.get(Role, profile.role_id)
        if role:
            role_name = role.name
            role_id = role.id
    return UserWithRoleOut(
        id=u.id, username=u.username, email=u.email or "",
        is_staff=u.is_staff, is_active=u.is_active,
        role_id=role_id, role_name=role_name,
        date_joined=u.date_joined,
    )


@router.get("", response_model=list[UserWithRoleOut])
def list_users(session: SessionDep):
    users = session.exec(select(User).order_by(User.date_joined.desc())).all()
    return [_to_user_with_role(u, session) for u in users]


@router.post("", response_model=UserWithRoleOut, status_code=201)
def create_user(data: UserCreate, session: SessionDep):
    existing = session.exec(
        select(User).where(User.username == data.username)
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="用户名已存在")
    user = User(
        username=data.username,
        email=data.email,
        hashed_password=security.get_password_hash(data.password),
        is_active=data.is_active if data.is_active is not None else True,
        is_superuser=data.is_superuser if data.is_superuser is not None else False,
        is_staff=data.is_staff if data.is_staff is not None else False,
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    profile = UserProfile(user_id=user.id)
    session.add(profile)
    session.commit()
    return _to_user_with_role(user, session)


@router.patch("/{user_id}", response_model=UserWithRoleOut)
def update_user(user_id: int, data: UserUpdateIn, session: SessionDep):
    u = session.get(User, user_id)
    if not u:
        raise HTTPException(status_code=404, detail="用户不存在")
    if data.username is not None:
        u.username = data.username
    if data.email is not None:
        u.email = data.email
    if data.password is not None:
        u.hashed_password = security.get_password_hash(data.password)
    if data.is_active is not None:
        u.is_active = data.is_active
    if data.is_superuser is not None:
        u.is_superuser = data.is_superuser
    if data.is_staff is not None:
        u.is_staff = data.is_staff
    session.add(u)
    session.commit()
    session.refresh(u)
    return _to_user_with_role(u, session)


@router.delete("/{user_id}", response_model=Message)
def delete_user(user_id: int, session: SessionDep):
    u = session.get(User, user_id)
    if not u:
        raise HTTPException(status_code=404, detail="用户不存在")
    # Delete associated profile first to avoid FK issues with SQLite
    profile = session.exec(select(UserProfile).where(UserProfile.user_id == user_id)).first()
    if profile:
        session.delete(profile)
        session.flush()
    session.delete(u)
    session.commit()
    return Message(message="用户已删除")


@router.post("/{user_id}/assign-role", response_model=AssignRoleSuccess)
def assign_role(user_id: int, data: AssignRoleIn, session: SessionDep):
    u = session.get(User, user_id)
    if not u:
        raise HTTPException(status_code=404, detail="用户不存在")
    role = session.get(Role, data.role_id)
    if not role:
        raise HTTPException(status_code=400, detail="角色不存在")
    profile = session.exec(
        select(UserProfile).where(UserProfile.user_id == user_id)
    ).first()
    if not profile:
        profile = UserProfile(user_id=user_id, role_id=data.role_id)
        session.add(profile)
    else:
        profile.role_id = data.role_id
        session.add(profile)
    session.commit()
    return AssignRoleSuccess(success=True)
