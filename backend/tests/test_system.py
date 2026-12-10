"""Тесты служебных эндпоинтов, обработки ошибок, CORS и конфигурации."""

from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api.deps import get_task_service
from app.core.config import Settings
from app.db.session import get_session
from app.main import app

ALLOWED_ORIGIN = "http://localhost:5173"
UNREACHABLE_DATABASE_URL = "postgresql+asyncpg://todo:secret-password@127.0.0.1:1/todo_test"


@pytest.fixture
async def unavailable_db_client() -> AsyncIterator[AsyncClient]:
    """Клиент, у которого БД недоступна (порт закрыт)."""
    broken_engine = create_async_engine(
        UNREACHABLE_DATABASE_URL, poolclass=NullPool, connect_args={"timeout": 1}
    )
    session_factory = async_sessionmaker(broken_engine, expire_on_commit=False)

    async def override_get_session() -> AsyncIterator[AsyncSession]:
        async with session_factory() as db_session:
            yield db_session

    app.dependency_overrides[get_session] = override_get_session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http_client:
        yield http_client
    app.dependency_overrides.clear()
    await broken_engine.dispose()


async def test_health_reports_database_ok(client: AsyncClient) -> None:
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


async def test_health_returns_503_when_database_is_down(
    unavailable_db_client: AsyncClient,
) -> None:
    response = await unavailable_db_client.get("/health")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "database": "unavailable"}


async def test_api_returns_503_without_leaking_details_when_database_is_down(
    unavailable_db_client: AsyncClient,
) -> None:
    response = await unavailable_db_client.get("/api/v1/tasks")

    assert response.status_code == 503
    assert response.json()["code"] == "service_unavailable"
    assert "secret-password" not in response.text
    assert "127.0.0.1" not in response.text


async def test_unexpected_error_returns_generic_500(client: AsyncClient) -> None:
    class BrokenService:
        async def list_tasks(self, **_: object) -> None:
            msg = "SECRET internal detail: password=hunter2"
            raise RuntimeError(msg)

    app.dependency_overrides[get_task_service] = BrokenService

    response = await client.get("/api/v1/tasks")

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error", "code": "internal_error"}
    assert "hunter2" not in response.text
    assert "Traceback" not in response.text
    assert response.headers.get("access-control-allow-origin") is None  # нет Origin в запросе


async def test_unexpected_error_response_still_carries_cors_headers(client: AsyncClient) -> None:
    class BrokenService:
        async def list_tasks(self, **_: object) -> None:
            raise RuntimeError

    app.dependency_overrides[get_task_service] = BrokenService

    response = await client.get("/api/v1/tasks", headers={"Origin": ALLOWED_ORIGIN})

    assert response.status_code == 500
    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN


async def test_unknown_route_returns_json_404(client: AsyncClient) -> None:
    response = await client.get("/api/v1/unknown")

    assert response.status_code == 404
    assert response.json()["code"] == "http_404"


async def test_method_not_allowed_returns_json_405(client: AsyncClient) -> None:
    response = await client.put("/api/v1/tasks")

    assert response.status_code == 405
    assert response.json()["code"] == "http_405"


async def test_cors_allows_configured_origin(client: AsyncClient) -> None:
    response = await client.options(
        "/api/v1/tasks",
        headers={
            "Origin": ALLOWED_ORIGIN,
            "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": "content-type",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN
    assert "PATCH" in response.headers["access-control-allow-methods"]


async def test_cors_rejects_foreign_origin(client: AsyncClient) -> None:
    response = await client.options(
        "/api/v1/tasks",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
    )

    assert "access-control-allow-origin" not in response.headers


async def test_openapi_documents_all_task_endpoints(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert set(paths["/api/v1/tasks"]) == {"get", "post"}
    assert set(paths["/api/v1/tasks/{task_id}"]) == {"get", "patch", "delete"}
    assert "/api/v1/tasks/stats" in paths
    assert "/health" in paths


async def test_swagger_ui_is_available(client: AsyncClient) -> None:
    response = await client.get("/docs")

    assert response.status_code == 200
    assert "swagger-ui" in response.text.lower()


# --- Конфигурация ----------------------------------------------------------------------------


def make_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {"database_url": "postgresql://u:p@host:5432/db"}
    values.update(overrides)
    return Settings(_env_file=None, **values)  # type: ignore[arg-type]


def test_database_url_is_normalized_for_asyncpg() -> None:
    assert make_settings().database_url == "postgresql+asyncpg://u:p@host:5432/db"
    assert make_settings(database_url="postgres://u:p@h/db").database_url.startswith(
        "postgresql+asyncpg://"
    )


def test_database_url_sslmode_is_converted_to_asyncpg_ssl() -> None:
    settings = make_settings(database_url="postgresql://u:p@h/db?sslmode=require")

    assert settings.database_url.endswith("?ssl=require")


def test_database_url_rejects_non_postgres_driver() -> None:
    with pytest.raises(ValidationError):
        make_settings(database_url="mysql://u:p@h/db")


def test_cors_origins_are_parsed_from_comma_separated_string() -> None:
    settings = make_settings(cors_origins="https://a.example/, https://b.example ,")

    assert settings.cors_origins == ["https://a.example", "https://b.example"]


def test_production_rejects_wildcard_cors() -> None:
    with pytest.raises(ValidationError):
        make_settings(environment="production", cors_origins="*")


def test_production_requires_cors_origins() -> None:
    with pytest.raises(ValidationError):
        make_settings(environment="production", cors_origins="")


def test_production_accepts_explicit_origins() -> None:
    settings = make_settings(environment="production", cors_origins="https://app.example")

    assert settings.is_production
    assert settings.cors_origins == ["https://app.example"]
