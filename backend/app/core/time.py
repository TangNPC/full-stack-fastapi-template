from datetime import datetime, time, tzinfo
from functools import lru_cache
from zoneinfo import ZoneInfo

from app.core.config import settings


@lru_cache
def get_app_timezone() -> tzinfo:
    return ZoneInfo(settings.APP_TIMEZONE)


def now_in_app_timezone() -> datetime:
    return datetime.now(get_app_timezone())


def today_bounds() -> tuple[datetime, datetime]:
    tz = get_app_timezone()
    today = now_in_app_timezone().date()
    return (
        datetime.combine(today, time.min, tzinfo=tz),
        datetime.combine(today, time.max, tzinfo=tz),
    )
