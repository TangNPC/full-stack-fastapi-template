import secrets
from pathlib import Path
from typing import Annotated, Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import (
    AnyUrl, BeforeValidator, EmailStr, HttpUrl, field_validator, model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing_extensions import Self

# Compute .env path relative to this file: core/config.py -> app -> backend -> repo root
_ENV_FILE = Path(__file__).resolve().parent.parent.parent.parent / ".env"


def parse_cors(v: Any) -> list[str] | str:
    if isinstance(v, str) and not v.startswith("["):
        return [i.strip() for i in v.split(",") if i.strip()]
    elif isinstance(v, list | str):
        return v
    raise ValueError(v)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE),
        env_ignore_empty=True,
        extra="ignore",
    )
    API_V1_STR: str = "/api/v1"
    SECRET_KEY: str = secrets.token_urlsafe(32)
    JWT_SECRET_KEY: str = ""
    STORAGE_SECRET_KEY: str = ""
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 8
    FRONTEND_HOST: str = "http://localhost:5174"
    ENVIRONMENT: Literal["local", "staging", "production"] = "local"
    HIDE_API_DOCS: bool = False

    BACKEND_CORS_ORIGINS: Annotated[
        list[AnyUrl] | str, BeforeValidator(parse_cors)
    ] = []

    @property
    def all_cors_origins(self) -> list[str]:
        origins = [str(o).rstrip("/") for o in self.BACKEND_CORS_ORIGINS] + [self.FRONTEND_HOST]
        # Also allow 127.0.0.1 variants for localhost origins
        extra = []
        for o in origins:
            if "localhost" in o:
                extra.append(o.replace("localhost", "127.0.0.1"))
        return origins + extra

    PROJECT_NAME: str = "Project Template"
    SENTRY_DSN: HttpUrl | None = None
    APP_TIMEZONE: str = "UTC"

    # Database
    DATABASE_URL: str = ""
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10
    REDIS_URL: str = ""

    # Superuser
    FIRST_SUPERUSER: str = "admin"
    FIRST_SUPERUSER_PASSWORD: str = "admin123"

    # Token verification
    TOKEN_VERIFY_URL: str = ""

    # Fastify internal URL (for kicking clients)
    FASTIFY_INTERNAL_URL: str = "http://127.0.0.1:18081"
    WINROBOT_SSL_VERIFY: bool = True

    @field_validator("APP_TIMEZONE")
    @classmethod
    def validate_app_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"Invalid APP_TIMEZONE: {value}") from exc
        return value

    @property
    def jwt_secret(self) -> str:
        return self.JWT_SECRET_KEY or self.SECRET_KEY

    @property
    def storage_secret(self) -> str:
        return self.STORAGE_SECRET_KEY or self.SECRET_KEY


settings = Settings()
