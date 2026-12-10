"""Модели БД. Импорт здесь регистрирует их в `Base.metadata` (нужно для Alembic)."""

from app.models.task import Task

__all__ = ["Task"]
