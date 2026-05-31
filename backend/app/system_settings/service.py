from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.system_settings.models import SystemSetting
from app.system_settings.schemas import (
    ScreenshotSettingsPublic,
    ScreenshotSettingsUpdate,
)

SCREENSHOT_JPEG_QUALITY_KEY = "screenshot_jpeg_quality"
DEFAULT_SCREENSHOT_JPEG_QUALITY = 96


def validate_screenshot_jpeg_quality(value: int) -> int:
    if not 1 <= value <= 100:
        raise ValueError("JPEG 质量必须在 1 到 100 之间")
    return value


async def get_screenshot_jpeg_quality(session: AsyncSession) -> int:
    setting = await session.get(SystemSetting, SCREENSHOT_JPEG_QUALITY_KEY)
    if not setting:
        return DEFAULT_SCREENSHOT_JPEG_QUALITY
    try:
        return validate_screenshot_jpeg_quality(int(setting.value))
    except (TypeError, ValueError):
        return DEFAULT_SCREENSHOT_JPEG_QUALITY


async def get_screenshot_settings(
    session: AsyncSession,
) -> ScreenshotSettingsPublic:
    setting = await session.get(SystemSetting, SCREENSHOT_JPEG_QUALITY_KEY)
    quality = DEFAULT_SCREENSHOT_JPEG_QUALITY
    updated_at = None
    if setting:
        try:
            quality = validate_screenshot_jpeg_quality(int(setting.value))
        except (TypeError, ValueError):
            quality = DEFAULT_SCREENSHOT_JPEG_QUALITY
        updated_at = setting.updated_at

    return ScreenshotSettingsPublic(
        jpeg_quality=quality,
        updated_at=updated_at,
    )


async def update_screenshot_settings(
    session: AsyncSession,
    data: ScreenshotSettingsUpdate,
) -> ScreenshotSettingsPublic:
    quality = validate_screenshot_jpeg_quality(data.jpeg_quality)
    setting = await session.get(SystemSetting, SCREENSHOT_JPEG_QUALITY_KEY)
    if not setting:
        setting = SystemSetting(
            key=SCREENSHOT_JPEG_QUALITY_KEY,
            value=str(quality),
        )
    else:
        setting.value = str(quality)

    session.add(setting)
    await session.commit()
    await session.refresh(setting)

    return ScreenshotSettingsPublic(
        jpeg_quality=quality,
        updated_at=setting.updated_at,
    )
