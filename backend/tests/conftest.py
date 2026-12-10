"""Фикстуры тестов.

Тесты работают только с отдельной БД, имя которой заканчивается на `_test`.
Схема создаётся реальными миграциями Alembic, а не `create_all()`, поэтому
тесты заодно проверяют сами миграции.
"""

import os
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

# Переменные окружения должны быть заданы ДО импорта приложения, чтобы даже
# случайно созданный движок приложения указывал на тестовую БД.
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://todo:todo@localhost:5433/todo_test",
)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["ENVIRONMENT"] = "test"
os.environ["CORS_ORIGINS"] = "http://localhost:5173"

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402
from sqlalchemy.ext.asyncio import (  # noqa: E402
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.db.session import get_session  # noqa: E402
from app.main import app  # noqa: E402

BACKEND_DIR = Path(__file__).resolve().parent.parent
TEST_DATABASE_SUFFIX = "_test"


def _assert_test_database(database_url: str) -> None:
    """Защита: тесты никогда не должны трогать нетестовую БД."""
    database_name = make_url(database_url).database or ""
    if not database_name.endswith(TEST_DATABASE_SUFFIX):
        pytest.exit(
            f"Refusing to run tests against database {database_name!r}: "
            f"its name must end with {TEST_DATABASE_SUFFIX!r}.",
            returncode=2,
        )


def _alembic_config(database_url: str) -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    return config


@pytest.fixture(scope="session")
def test_database_url() -> str:
    """URL тестовой БД в формате asyncpg (после нормализации настройками)."""
    url = get_settings().database_url
    _assert_test_database(url)
    return url


@pytest.fixture(scope="session", autouse=True)
def migrated_database(test_database_url: str) -> Iterator[None]:
    """Пересоздаёт схему тестовой БД миграциями: downgrade base -> upgrade head."""
    config = _alembic_config(test_database_url)
    try:
        command.downgrade(config, "base")
        command.upgrade(config, "head")
    except Exception as error:
        database = make_url(test_database_url)
        pytest.exit(
            "Cannot prepare the test database "
            f"{database.database!r} at {database.host}:{database.port} "
            f"as user {database.username!r}: {error.__class__.__name__}: {error}\n"
            "Create the database/role or set TEST_DATABASE_URL, e.g.\n"
            "  TEST_DATABASE_URL=postgresql+asyncpg://USER:PASS@localhost:5433/todo_test pytest\n"
            "See README: 'Локальный запуск без Docker'.",
            returncode=2,
        )
    yield


@pytest.fixture
async def engine(test_database_url: str) -> AsyncIterator[AsyncEngine]:
    """Движок на время одного теста (NullPool: без соединений между event loop'ами)."""
    test_engine = create_async_engine(test_database_url, poolclass=NullPool)
    async with test_engine.begin() as connection:
        await connection.execute(text("TRUNCATE TABLE tasks"))
    yield test_engine
    await test_engine.dispose()


@pytest.fixture
async def session(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    """Отдельная сессия для прямых проверок состояния БД."""
    async with async_sessionmaker(engine, expire_on_commit=False)() as db_session:
        yield db_session


@pytest.fixture
async def client(engine: AsyncEngine) -> AsyncIterator[AsyncClient]:
    """HTTP-клиент, работающий с приложением in-process и тестовой БД."""
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def override_get_session() -> AsyncIterator[AsyncSession]:
        async with session_factory() as db_session:
            yield db_session

    app.dependency_overrides[get_session] = override_get_session
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client
    app.dependency_overrides.clear()
