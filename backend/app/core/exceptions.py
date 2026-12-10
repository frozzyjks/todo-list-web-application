"""Доменные исключения и их преобразование в HTTP-ответы."""

import logging
from collections.abc import Awaitable, Callable
from uuid import UUID

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.exc import InterfaceError, OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)

HTTP_422_VALIDATION_ERROR = 422


class FieldError(BaseModel):
    """Ошибка валидации конкретного поля."""

    field: str
    message: str


class ErrorResponse(BaseModel):
    """Единый формат тела ошибки."""

    detail: str
    code: str
    errors: list[FieldError] | None = None


class AppError(Exception):
    """Базовое прикладное исключение с HTTP-статусом и машинным кодом."""

    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    code: str = "internal_error"
    message: str = "Internal server error"

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.message
        super().__init__(self.message)


class TaskNotFoundError(AppError):
    """Задача с указанным идентификатором не найдена."""

    status_code = status.HTTP_404_NOT_FOUND
    code = "task_not_found"

    def __init__(self, task_id: UUID) -> None:
        super().__init__(f"Task {task_id} not found")


class EmptyUpdateError(AppError):
    """В запросе на изменение не передано ни одного поля."""

    status_code = status.HTTP_400_BAD_REQUEST
    code = "empty_update"
    message = "Provide at least one field to update: title or is_completed"


def error_response(
    status_code: int,
    detail: str,
    code: str,
    errors: list[FieldError] | None = None,
) -> JSONResponse:
    """Собирает JSON-ответ с ошибкой в едином формате."""
    body = ErrorResponse(detail=detail, code=code, errors=errors)
    return JSONResponse(status_code=status_code, content=body.model_dump(exclude_none=True))


def _format_field(location: tuple[str | int, ...]) -> str:
    """Формирует имя поля из пути ошибки валидации (без `body`/`query`)."""
    parts = [str(part) for part in location if part not in {"body", "query", "path"}]
    return ".".join(parts) or "request"


async def _handle_app_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, AppError)  # noqa: S101
    return error_response(exc.status_code, exc.message, exc.code)


async def _handle_validation_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)  # noqa: S101
    errors = [
        FieldError(field=_format_field(tuple(item["loc"])), message=str(item["msg"]))
        for item in exc.errors()
    ]
    return error_response(
        HTTP_422_VALIDATION_ERROR,
        "Request validation failed",
        "validation_error",
        errors,
    )


async def _handle_http_exception(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)  # noqa: S101
    return error_response(exc.status_code, str(exc.detail), f"http_{exc.status_code}")


async def _handle_database_unavailable(_: Request, exc: Exception) -> JSONResponse:
    logger.error("Database is unavailable: %s", exc.__class__.__name__, exc_info=exc)
    return error_response(
        status.HTTP_503_SERVICE_UNAVAILABLE,
        "Service temporarily unavailable. Please try again later.",
        "service_unavailable",
    )


def unexpected_error_response() -> JSONResponse:
    """Ответ 500 без технических подробностей."""
    return error_response(
        status.HTTP_500_INTERNAL_SERVER_ERROR,
        "Internal server error",
        "internal_error",
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Регистрирует обработчики исключений приложения."""
    handlers: dict[type[Exception], Callable[[Request, Exception], Awaitable[JSONResponse]]] = {
        AppError: _handle_app_error,
        RequestValidationError: _handle_validation_error,
        StarletteHTTPException: _handle_http_exception,
        OperationalError: _handle_database_unavailable,
        InterfaceError: _handle_database_unavailable,
        OSError: _handle_database_unavailable,
        TimeoutError: _handle_database_unavailable,
    }
    for exception_type, handler in handlers.items():
        app.add_exception_handler(exception_type, handler)
