"""Конфигурация приложения, читаемая из переменных окружения."""

from enum import StrEnum
from functools import lru_cache
from typing import Annotated, Any, Self

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from sqlalchemy.engine import make_url

ASYNC_DRIVER_NAME = "postgresql+asyncpg"
SYNC_DRIVER_NAMES = frozenset({"postgres", "postgresql", "postgresql+psycopg2"})
WILDCARD_ORIGIN = "*"


class Environment(StrEnum):
    """Окружение, в котором запущено приложение."""

    DEVELOPMENT = "development"
    PRODUCTION = "production"
    TEST = "test"


class Settings(BaseSettings):
    """Настройки приложения. Значения берутся из переменных окружения и `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Todo List API"
    app_version: str = "1.0.0"
    environment: Environment = Environment.DEVELOPMENT
    log_level: str = "INFO"

    database_url: str
    db_pool_size: int = 5
    db_max_overflow: int = 5
    db_pool_timeout_seconds: int = 10
    db_connect_timeout_seconds: int = 10
    db_echo: bool = False

    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:5173"]

    @property
    def is_production(self) -> bool:
        """Признак production-окружения."""
        return self.environment is Environment.PRODUCTION

    @field_validator("database_url", mode="after")
    @classmethod
    def _normalize_database_url(cls, value: str) -> str:
        """Приводит URL к формату драйвера asyncpg.

        Managed-провайдеры (Render, Railway, Neon) выдают URL вида
        `postgres://...` или `postgresql://...?sslmode=require`, а SQLAlchemy
        с asyncpg требует `postgresql+asyncpg://` и параметр `ssl` вместо `sslmode`.
        """
        url = make_url(value)
        if url.drivername in SYNC_DRIVER_NAMES:
            url = url.set(drivername=ASYNC_DRIVER_NAME)
        if url.drivername != ASYNC_DRIVER_NAME:
            msg = f"Unsupported DATABASE_URL driver: {url.drivername!r}. PostgreSQL is required."
            raise ValueError(msg)

        query = dict(url.query)
        if "sslmode" in query:
            query["ssl"] = str(query.pop("sslmode"))
        # Параметры libpq, которые asyncpg не принимает в виде kwargs.
        query.pop("channel_binding", None)
        return url.set(query=query).render_as_string(hide_password=False)

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _parse_cors_origins(cls, value: Any) -> Any:
        """Разбирает список origin'ов из строки через запятую или JSON-массива."""
        if isinstance(value, str):
            stripped = value.strip()
            if stripped.startswith("["):
                import json

                value = json.loads(stripped)
            else:
                value = stripped.split(",")
        if isinstance(value, list):
            return [str(item).strip().rstrip("/") for item in value if str(item).strip()]
        return value

    @model_validator(mode="after")
    def _validate_production_cors(self) -> Self:
        """В production запрещает wildcard и пустой список origin'ов."""
        if self.is_production:
            if not self.cors_origins:
                msg = "CORS_ORIGINS must be set in production"
                raise ValueError(msg)
            if WILDCARD_ORIGIN in self.cors_origins:
                msg = "Wildcard CORS origin is not allowed in production"
                raise ValueError(msg)
        return self


@lru_cache
def get_settings() -> Settings:
    """Возвращает кэшированный экземпляр настроек."""
    return Settings()  # type: ignore[call-arg]
