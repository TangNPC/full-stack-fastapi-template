from datetime import datetime

from sqlmodel import SQLModel

from app.core.base import CustomModel


class AppPublic(CustomModel):
    id: int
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
    last_run_time: datetime | None = None
    next_run_time: datetime | None = None
    created_by_name: str | None = None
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
    yd_account_id: int | None = None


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
    yd_account_id: int | None = None
