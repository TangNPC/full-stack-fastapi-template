import uuid
from datetime import datetime, timezone
from typing import Optional

from pydantic import EmailStr
from sqlalchemy import DateTime, Text, String, UniqueConstraint, text as sa_text
from sqlmodel import Field, Relationship, SQLModel, Column, JSON


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ============================================
# Feature permissions definition
# ============================================
FEATURE_PERMISSIONS = {
    "dashboard": "首页",
    "yd_accounts": "账号管理",
    "apps": "应用管理",
    "dispatch": "指令下发",
    "remote": "终端管理",
    "work_queue": "工作队列",
    "account": "账户设置",
    "settings": "系统设置",
    "user_management": "用户管理",
    "role_management": "角色管理",
}


# ============================================
# User & Auth
# ============================================
class UserBase(SQLModel):
    username: str = Field(unique=True, index=True, max_length=150)
    email: str = Field(default="", max_length=254)
    is_active: bool = True
    is_superuser: bool = False
    is_staff: bool = False


class User(UserBase, table=True):
    __tablename__ = "xbot_user"

    id: int = Field(default=None, primary_key=True)
    hashed_password: str = Field(sa_column=Column(String(128)))
    first_name: str = Field(default="", max_length=150)
    last_name: str = Field(default="", max_length=150)
    date_joined: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"onupdate": utcnow},
    )

    # relationships
    profile: Optional["UserProfile"] = Relationship(back_populates="user", sa_relationship_kwargs={"uselist": False})
    platforms: list["Platform"] = Relationship(back_populates="created_by_user")
    shops: list["Shop"] = Relationship(back_populates="created_by_user")
    apps: list["App"] = Relationship(back_populates="created_by_user")
    task_templates: list["TaskTemplate"] = Relationship(back_populates="created_by_user")
    yd_accounts: list["YDAccount"] = Relationship(back_populates="created_by_user")
    terminal_tokens: list["TerminalToken"] = Relationship(back_populates="created_by_user")
    work_queues: list["WorkQueue"] = Relationship(back_populates="created_by_user")
    executions: list["TaskExecution"] = Relationship(back_populates="executed_by_user")


class UserCreate(UserBase):
    password: str = Field(min_length=1, max_length=128)


class UserUpdate(SQLModel):
    username: str | None = None
    email: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    is_active: bool | None = None
    is_staff: bool | None = None


class UserPublic(UserBase):
    id: int
    first_name: str = ""
    last_name: str = ""
    date_joined: datetime | None = None
    role_name: str | None = None
    permissions: dict | None = None


class UsersPublic(SQLModel):
    data: list[UserPublic]
    count: int


class ChangePasswordIn(SQLModel):
    old_password: str
    new_password: str
    new_password2: str


class Token(SQLModel):
    access_token: str
    refresh_token: str | None = None
    token_type: str = "bearer"


class TokenPayload(SQLModel):
    sub: str | None = None


class Message(SQLModel):
    message: str


# ============================================
# Role & UserProfile
# ============================================
class RoleBase(SQLModel):
    name: str = Field(unique=True, max_length=100)
    description: str | None = Field(default=None, sa_column=Column(Text))
    is_system: bool = False
    permissions: dict = Field(default_factory=dict, sa_column=Column(JSON))


class Role(RoleBase, table=True):
    __tablename__ = "xbot_role"

    id: int = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"onupdate": utcnow},
    )

    users: list["UserProfile"] = Relationship(back_populates="role")


class RolePublic(RoleBase):
    id: int
    users_count: int = 0
    created_at: datetime | None = None
    updated_at: datetime | None = None


class RolesPublic(SQLModel):
    data: list[RolePublic]
    count: int


class RoleCreate(SQLModel):
    name: str
    description: str | None = None
    permissions: dict = {}


class RoleUpdate(SQLModel):
    name: str | None = None
    description: str | None = None
    permissions: dict | None = None


class UserProfile(SQLModel, table=True):
    __tablename__ = "xbot_user_profile"

    id: int = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="xbot_user.id", unique=True, ondelete="CASCADE")
    role_id: int | None = Field(default=None, foreign_key="xbot_role.id", ondelete="SET NULL")
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"onupdate": utcnow},
    )

    user: User = Relationship(back_populates="profile")
    role: Role | None = Relationship(back_populates="users")


class AssignRoleIn(SQLModel):
    role_id: int


class UserPermissionsOut(SQLModel):
    id: int
    username: str
    email: str
    first_name: str = ""
    last_name: str = ""
    date_joined: datetime | None = None
    role_name: str | None = None
    permissions: dict = {}


# ============================================
# Platform
# ============================================
class PlatformBase(SQLModel):
    name: str = Field(unique=True, max_length=100)
    code: str = Field(unique=True, max_length=50)
    description: str | None = Field(default=None, sa_column=Column(Text))
    api_base_url: str | None = Field(default=None, max_length=200)
    is_active: bool = True


class Platform(PlatformBase, table=True):
    __tablename__ = "xbot_platform"

    id: int = Field(default=None, primary_key=True)
    created_by_id: int | None = Field(default=None, foreign_key="xbot_user.id", ondelete="SET NULL")
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"onupdate": utcnow},
    )

    created_by_user: User | None = Relationship(back_populates="platforms")
    shops: list["Shop"] = Relationship(back_populates="platform")


class PlatformPublic(PlatformBase):
    id: int
    shops_count: int = 0
    created_by_name: str | None = None
    created_at: datetime | None = None


class PlatformsPublic(SQLModel):
    data: list[PlatformPublic]
    count: int


class PlatformCreate(SQLModel):
    name: str
    code: str
    description: str | None = None
    api_base_url: str | None = None
    is_active: bool = True


class PlatformUpdate(SQLModel):
    name: str | None = None
    code: str | None = None
    description: str | None = None
    api_base_url: str | None = None
    is_active: bool | None = None


# ============================================
# AppShopLink (many-to-many junction) - must be before Shop and App
# ============================================
class AppShopLink(SQLModel, table=True):
    __tablename__ = "xbot_app_shop"
    app_id: int = Field(foreign_key="xbot_app.id", primary_key=True, ondelete="CASCADE")
    shop_id: int = Field(foreign_key="xbot_shop.id", primary_key=True, ondelete="CASCADE")


# ============================================
# Shop
# ============================================
class ShopBase(SQLModel):
    name: str = Field(max_length=200)
    shop_id: str = Field(max_length=100)
    shop_url: str | None = Field(default=None, max_length=200)
    config: dict = Field(default_factory=dict, sa_column=Column(JSON))
    is_active: bool = True
    last_sync_time: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))


class Shop(ShopBase, table=True):
    __tablename__ = "xbot_shop"
    __table_args__ = (
        UniqueConstraint("platform_id", "shop_id"),
    )

    id: int = Field(default=None, primary_key=True)
    platform_id: int = Field(foreign_key="xbot_platform.id", ondelete="CASCADE")
    created_by_id: int | None = Field(default=None, foreign_key="xbot_user.id", ondelete="SET NULL")
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"onupdate": utcnow},
    )

    platform: Platform = Relationship(back_populates="shops")
    created_by_user: User | None = Relationship(back_populates="shops")
    apps: list["App"] = Relationship(back_populates="shops", link_model=AppShopLink)
    executions: list["TaskExecution"] = Relationship(back_populates="shop")


class ShopPublic(ShopBase):
    id: int
    platform_id: int
    platform_name: str | None = None
    platform_code: str | None = None
    created_by_name: str | None = None
    tasks_count: int = 0
    created_at: datetime | None = None


class ShopsPublic(SQLModel):
    data: list[ShopPublic]
    count: int


class ShopCreate(SQLModel):
    platform_id: int
    name: str
    shop_id: str
    shop_url: str | None = None
    config: dict = {}
    is_active: bool = True


class ShopUpdate(SQLModel):
    name: str | None = None
    shop_id: str | None = None
    shop_url: str | None = None
    config: dict | None = None
    is_active: bool | None = None


# ============================================
# Task Template
# ============================================
class TaskTemplateBase(SQLModel):
    name: str = Field(max_length=200)
    task_type: str = Field(max_length=50)
    description: str | None = Field(default=None, sa_column=Column(Text))
    default_config: dict = Field(default_factory=dict, sa_column=Column(JSON))
    is_active: bool = True


class TaskTemplate(TaskTemplateBase, table=True):
    __tablename__ = "xbot_task_template"

    id: int = Field(default=None, primary_key=True)
    platform_id: int | None = Field(default=None, foreign_key="xbot_platform.id", ondelete="CASCADE")
    created_by_id: int | None = Field(default=None, foreign_key="xbot_user.id", ondelete="SET NULL")
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"onupdate": utcnow},
    )

    created_by_user: User | None = Relationship(back_populates="task_templates")
    apps: list["App"] = Relationship(back_populates="template")


class TaskTemplatePublic(TaskTemplateBase):
    id: int
    created_at: datetime | None = None


class TaskTemplatesPublic(SQLModel):
    data: list[TaskTemplatePublic]
    count: int


class TaskTemplateCreate(SQLModel):
    name: str
    task_type: str
    description: str | None = None
    default_config: dict = {}
    is_active: bool = True
    platform_id: int | None = None


class TaskTemplateUpdate(SQLModel):
    name: str | None = None
    task_type: str | None = None
    description: str | None = None
    default_config: dict | None = None
    is_active: bool | None = None


# ============================================
# YD Account
# ============================================
class YDAccountBase(SQLModel):
    name: str = Field(max_length=100)
    username: str = Field(max_length=200)
    status: str = Field(default="offline", max_length=20)
    last_login: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    is_default: bool = False


class YDAccount(YDAccountBase, table=True):
    __tablename__ = "xbot_yd_account"

    id: int = Field(default=None, primary_key=True)
    password: str = Field(sa_column=Column(String(500)))
    access_token: str = Field(default="", sa_column=Column(Text))
    refresh_token: str = Field(default="", sa_column=Column(Text))
    token_expires_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    created_by_id: int | None = Field(default=None, foreign_key="xbot_user.id", ondelete="SET NULL")
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"onupdate": utcnow},
    )

    created_by_user: User | None = Relationship(back_populates="yd_accounts")
    apps: list["App"] = Relationship(back_populates="yd_account")

    def get_decrypted_password(self) -> str:
        from app.core.config import settings
        from app.crypto import decrypt_storage
        if not self.password:
            return ""
        try:
            return decrypt_storage(self.password, settings.SECRET_KEY)
        except Exception:
            return self.password


class YDAccountPublic(YDAccountBase):
    id: int
    access_token: str = ""
    token_expires_at: datetime | None = None
    created_by_name: str | None = None
    created_at: datetime | None = None


class YDAccountsPublic(SQLModel):
    data: list[YDAccountPublic]
    count: int


class YDAccountCreate(SQLModel):
    name: str = ""
    account: str = ""  # maps to username
    username: str = ""
    password: str


class YDAccountUpdate(SQLModel):
    name: str | None = None
    username: str | None = None
    password: str | None = None


# ============================================
# Terminal Token
# ============================================
class TerminalTokenBase(SQLModel):
    name: str = Field(max_length=200)
    token: str = Field(unique=True, max_length=64)
    is_active: bool = True
    last_used_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    bind_machine: str | None = Field(default=None, max_length=128)


class TerminalToken(TerminalTokenBase, table=True):
    __tablename__ = "xbot_terminal_token"

    id: int = Field(default=None, primary_key=True)
    created_by_id: int | None = Field(default=None, foreign_key="xbot_user.id", ondelete="SET NULL")
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"onupdate": utcnow},
    )

    created_by_user: User | None = Relationship(back_populates="terminal_tokens")


class TerminalTokenPublic(TerminalTokenBase):
    id: int
    created_by_name: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class TerminalTokensPublic(SQLModel):
    data: list[TerminalTokenPublic]
    count: int


class TerminalTokenCreate(SQLModel):
    name: str


class TerminalTokenUpdate(SQLModel):
    name: str | None = None
    is_active: bool | None = None


class TerminalTokenVerifyIn(SQLModel):
    token: str
    clientId: str | None = None


# ============================================
# App
# ============================================
class AppBase(SQLModel):
    name: str = Field(max_length=200)
    task_type: str = Field(default="custom", max_length=50)
    description: str | None = Field(default=None, sa_column=Column(Text))
    cron_expression: str = Field(default="", max_length=100)
    priority: int = Field(default=2)
    timeout: int = Field(default=300)
    config: dict = Field(default_factory=dict, sa_column=Column(JSON))
    max_retry_times: int = Field(default=3)
    retry_interval: int = Field(default=300)
    enable_notification: bool = False
    notification_emails: str = Field(default="", max_length=1000)
    notification_webhooks: str = Field(default="", max_length=1000)
    is_active: bool = True
    last_run_time: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    next_run_time: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))


class App(AppBase, table=True):
    __tablename__ = "xbot_app"

    id: int = Field(default=None, primary_key=True)
    template_id: int | None = Field(default=None, foreign_key="xbot_task_template.id", ondelete="SET NULL")
    yd_account_id: int | None = Field(default=None, foreign_key="xbot_yd_account.id", ondelete="SET NULL")
    created_by_id: int | None = Field(default=None, foreign_key="xbot_user.id", ondelete="SET NULL")
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"onupdate": utcnow},
    )

    template: TaskTemplate | None = Relationship(back_populates="apps")
    yd_account: YDAccount | None = Relationship(back_populates="apps")
    created_by_user: User | None = Relationship(back_populates="apps")
    shops: list[Shop] = Relationship(back_populates="apps", link_model=AppShopLink)
    executions: list["TaskExecution"] = Relationship(back_populates="app")


class AppPublic(AppBase):
    id: int
    shops_count: int = 0
    created_by_name: str | None = None
    template_name: str | None = None
    yd_account_id: int | None = None
    yd_account_name: str | None = None
    yd_account_username: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class AppsPublic(SQLModel):
    data: list[AppPublic]
    count: int


class AppCreate(SQLModel):
    name: str
    task_type: str = "custom"
    description: str | None = None
    cron_expression: str = ""
    priority: int = 2
    timeout: int = 300
    config: dict = {}
    max_retry_times: int = 3
    retry_interval: int = 300
    enable_notification: bool = False
    notification_emails: str = ""
    notification_webhooks: str = ""
    is_active: bool = True
    template_id: int | None = None
    yd_account_id: int | None = None
    shop_ids: list[int] = []


class AppUpdate(SQLModel):
    name: str | None = None
    task_type: str | None = None
    description: str | None = None
    cron_expression: str | None = None
    priority: int | None = None
    timeout: int | None = None
    config: dict | None = None
    max_retry_times: int | None = None
    retry_interval: int | None = None
    enable_notification: bool | None = None
    notification_emails: str | None = None
    notification_webhooks: str | None = None
    is_active: bool | None = None
    template_id: int | None = None
    yd_account_id: int | None = None
    shop_ids: list[int] | None = None


# ============================================
# Task Execution
# ============================================
class TaskExecutionBase(SQLModel):
    execution_date: datetime
    status: str = Field(default="pending", max_length=20)
    start_time: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    end_time: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    duration: int | None = None
    retry_count: int = 0
    last_retry_time: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    result_message: str | None = Field(default=None, sa_column=Column(Text))
    error_message: str | None = Field(default=None, sa_column=Column(Text))
    error_traceback: str | None = Field(default=None, sa_column=Column(Text))
    extra_data: dict = Field(default_factory=dict, sa_column=Column(JSON))
    executor_ip: str | None = Field(default=None, max_length=50)
    executor_hostname: str | None = Field(default=None, max_length=255)
    executed_by_id: int | None = Field(default=None, foreign_key="xbot_user.id", ondelete="SET NULL")


class TaskExecution(TaskExecutionBase, table=True):
    __tablename__ = "xbot_execution"

    id: int = Field(default=None, primary_key=True)
    app_id: int = Field(foreign_key="xbot_app.id", ondelete="CASCADE")
    shop_id: int = Field(foreign_key="xbot_shop.id", ondelete="CASCADE")
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"onupdate": utcnow},
    )

    app: App = Relationship(back_populates="executions")
    shop: Shop = Relationship(back_populates="executions")
    executed_by_user: User | None = Relationship(back_populates="executions")
    logs: list["TaskLog"] = Relationship(back_populates="execution")


class TaskExecutionPublic(TaskExecutionBase):
    id: int
    app_id: int
    shop_id: int
    task_name: str | None = None
    task_type: str | None = None
    shop_name: str | None = None
    platform_name: str | None = None
    executed_by_name: str | None = None
    created_at: datetime | None = None


class TaskExecutionsPublic(SQLModel):
    data: list[TaskExecutionPublic]
    count: int


class TaskExecutionCreate(SQLModel):
    app_id: int
    shop_id: int
    execution_date: datetime
    status: str = "pending"


# ============================================
# Task Log
# ============================================
class TaskLogBase(SQLModel):
    level: str = Field(default="INFO", max_length=20)
    message: str = Field(sa_column=Column(Text))
    extra_info: dict = Field(default_factory=dict, sa_column=Column(JSON))


class TaskLog(TaskLogBase, table=True):
    __tablename__ = "xbot_execution_log"

    id: int = Field(default=None, primary_key=True)
    execution_id: int = Field(foreign_key="xbot_execution.id", ondelete="CASCADE")
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"onupdate": utcnow},
    )

    execution: TaskExecution = Relationship(back_populates="logs")


class TaskLogPublic(TaskLogBase):
    id: int
    execution_id: int
    created_at: datetime | None = None


class TaskLogsPublic(SQLModel):
    data: list[TaskLogPublic]
    count: int


# ============================================
# Notification
# ============================================
class NotificationBase(SQLModel):
    notification_type: str = Field(max_length=20)
    recipient: str = Field(max_length=500)
    subject: str = Field(max_length=200)
    content: str = Field(sa_column=Column(Text))
    status: str = Field(default="pending", max_length=20)
    sent_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    error_message: str | None = Field(default=None, sa_column=Column(Text))


class Notification(NotificationBase, table=True):
    __tablename__ = "xbot_notification"

    id: int = Field(default=None, primary_key=True)
    execution_id: int = Field(foreign_key="xbot_execution.id", ondelete="CASCADE")
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"onupdate": utcnow},
    )


class NotificationPublic(NotificationBase):
    id: int
    execution_id: int
    created_at: datetime | None = None


class NotificationsPublic(SQLModel):
    data: list[NotificationPublic]
    count: int


# ============================================
# Work Queue
# ============================================
class WorkQueueBase(SQLModel):
    name: str = Field(unique=True, max_length=200)
    description: str | None = Field(default=None, sa_column=Column(Text))
    max_retry_times: int = 3
    timeout_seconds: int = 3600
    max_concurrent: int = 1
    is_active: bool = True
    is_paused: bool = False
    total_items: int = 0
    pending_items: int = 0
    processing_items: int = 0
    completed_items: int = 0
    failed_items: int = 0


class WorkQueue(WorkQueueBase, table=True):
    __tablename__ = "xbot_work_queue"

    id: int = Field(default=None, primary_key=True)
    created_by_id: int | None = Field(default=None, foreign_key="xbot_user.id", ondelete="SET NULL")
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"onupdate": utcnow},
    )

    created_by_user: User | None = Relationship(back_populates="work_queues")
    items: list["WorkQueueItem"] = Relationship(back_populates="queue")


class WorkQueuePublic(WorkQueueBase):
    id: int
    created_at: datetime | None = None
    updated_at: datetime | None = None


class WorkQueuesPublic(SQLModel):
    data: list[WorkQueuePublic]
    count: int


class WorkQueueCreate(SQLModel):
    name: str
    description: str | None = None
    max_retry_times: int = 3
    timeout_seconds: int = 3600
    max_concurrent: int = 1


class WorkQueueUpdate(SQLModel):
    name: str | None = None
    description: str | None = None
    max_retry_times: int | None = None
    timeout_seconds: int | None = None
    max_concurrent: int | None = None


# ============================================
# Work Queue Item
# ============================================
class WorkQueueItemBase(SQLModel):
    name: str = Field(max_length=500)
    priority: int = 2
    business_data: dict = Field(default_factory=dict, sa_column=Column(JSON))
    status: str = Field(default="queued", max_length=20)
    effective_time: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    expire_time: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    worker_id: str | None = Field(default=None, max_length=100)
    worker_ip: str | None = Field(default=None, max_length=50)
    worker_hostname: str | None = Field(default=None, max_length=255)
    start_time: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    end_time: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    retry_count: int = 0
    max_retry_times: int = 3
    last_retry_time: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    result_message: str | None = Field(default=None, sa_column=Column(Text))
    error_message: str | None = Field(default=None, sa_column=Column(Text))
    error_traceback: str | None = Field(default=None, sa_column=Column(Text))
    description: str | None = Field(default=None, sa_column=Column(Text))
    extra_data: dict = Field(default_factory=dict, sa_column=Column(JSON))


class WorkQueueItem(WorkQueueItemBase, table=True):
    __tablename__ = "xbot_work_queue_item"

    id: int = Field(default=None, primary_key=True)
    queue_id: int = Field(foreign_key="xbot_work_queue.id", ondelete="CASCADE")
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"onupdate": utcnow},
    )

    queue: WorkQueue = Relationship(back_populates="items")


class WorkQueueItemPublic(WorkQueueItemBase):
    id: int
    queue_id: int
    created_at: datetime | None = None
    updated_at: datetime | None = None


class WorkQueueItemsPublic(SQLModel):
    data: list[WorkQueueItemPublic]
    count: int


class WorkQueueItemCreate(SQLModel):
    queue_id: int
    name: str
    priority: int = 2
    business_data: dict = {}
    effective_time: datetime | None = None
    expire_time: datetime | None = None
    description: str | None = None
    extra_data: dict = {}


class WorkQueueItemBatchCreate(SQLModel):
    queue_id: int
    items: list[WorkQueueItemCreate]


class WorkQueueItemClaim(SQLModel):
    worker_id: str
    worker_ip: str | None = None
    worker_hostname: str | None = None


class WorkQueueItemComplete(SQLModel):
    result_message: str = ""


class WorkQueueItemFail(SQLModel):
    error_message: str = ""
    error_traceback: str = ""


class WorkQueueItemHold(SQLModel):
    description: str = ""


class WorkQueueItemReenqueue(SQLModel):
    effective_time: datetime | None = None
    expire_time: datetime | None = None
    description: str = ""


# ============================================
# Dashboard
# ============================================
class DashboardStats(SQLModel):
    apps_count: int = 0
    today_pending: int = 0
    today_executions: int = 0
    today_success: int = 0
    today_failed: int = 0
    platforms_count: int = 0
    shops_count: int = 0
