"""Точка входа FastAPI-приложения."""

import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text

from app.api.deps import SessionDep
from app.api.v1.router import api_router
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers, unexpected_error_response
from app.db.session import engine

logger = logging.getLogger(__name__)

API_V1_PREFIX = "/api/v1"
ALLOWED_METHODS = ["GET", "POST", "PATCH", "DELETE", "OPTIONS"]
ALLOWED_HEADERS = ["Content-Type", "Accept"]
CORS_MAX_AGE_SECONDS = 600


class HealthResponse(BaseModel):
    """Результат проверки работоспособности."""

    status: Literal["ok", "unavailable"]
    database: Literal["ok", "unavailable"]


def configure_logging(settings: Settings) -> None:
    """Настраивает формат и уровень логирования приложения."""
    logging.basicConfig(
        level=settings.log_level.upper(),
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Освобождает пул соединений при остановке приложения."""
    logger.info("Application started")
    yield
    await engine.dispose()
    logger.info("Application stopped")


async def catch_unexpected_errors(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    """Превращает необработанные исключения в безопасный ответ 500.

    Middleware находится внутри CORSMiddleware, поэтому даже 500-ответ содержит
    CORS-заголовки, и браузер показывает реальную ошибку, а не «CORS error».
    """
    try:
        return await call_next(request)
    except Exception:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return unexpected_error_response()


def create_app() -> FastAPI:
    """Фабрика приложения."""
    settings = get_settings()
    configure_logging(settings)

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="REST API для управления личными задачами.",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    app.middleware("http")(catch_unexpected_errors)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=ALLOWED_METHODS,
        allow_headers=ALLOWED_HEADERS,
        max_age=CORS_MAX_AGE_SECONDS,
    )
    register_exception_handlers(app)
    app.include_router(api_router, prefix=API_V1_PREFIX)

    @app.get(
        "/health",
        response_model=HealthResponse,
        responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": HealthResponse}},
        tags=["system"],
        summary="Health check",
    )
    async def health(session: SessionDep) -> HealthResponse | JSONResponse:
        """Check that the API is running and the database is reachable."""
        try:
            await session.execute(text("SELECT 1"))
        except Exception:
            logger.exception("Health check: database is unavailable")
            body = HealthResponse(status="unavailable", database="unavailable")
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content=body.model_dump(),
            )
        return HealthResponse(status="ok", database="ok")

    return app


app = create_app()
