"""Подключение к БД и управление асинхронными сессиями."""

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings, get_settings


def create_engine(settings: Settings) -> AsyncEngine:
    """Создаёт асинхронный движок SQLAlchemy по настройкам приложения."""
    return create_async_engine(
        settings.database_url,
        echo=settings.db_echo,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_timeout=settings.db_pool_timeout_seconds,
        # Проверка соединения перед выдачей из пула: переживает рестарты БД.
        pool_pre_ping=True,
        connect_args={"timeout": settings.db_connect_timeout_seconds},
    )


engine = create_engine(get_settings())
SessionFactory = async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI-зависимость: выдаёт сессию и гарантированно закрывает её.

    При необработанном исключении незавершённая транзакция откатывается
    при выходе из контекстного менеджера.
    """
    async with SessionFactory() as session:
        yield session
