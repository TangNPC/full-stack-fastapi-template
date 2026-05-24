from datetime import datetime

from app.core.base import CustomModel


class LoginRecordPublic(CustomModel):
    id: int
    user_id: int | None = None
    username: str
    ip_address: str = ""
    user_agent: str = ""
    logged_in_at: datetime
