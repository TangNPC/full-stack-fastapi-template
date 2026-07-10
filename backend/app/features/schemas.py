from datetime import datetime

from app.core.base import CustomModel


class FeatureNodePublic(CustomModel):
    key: str
    title: str
    description: str | None = None
    path: str | None = None
    icon: str | None = None
    parent_key: str | None = None
    permission_key: str | None = None
    nav_location: str | None = None
    sort_order: int = 0
    visible: bool = True
    is_group: bool = False
    show_in_role_editor: bool = True
    created_at: datetime | None = None
    updated_at: datetime | None = None
    children: list["FeatureNodePublic"] = []

