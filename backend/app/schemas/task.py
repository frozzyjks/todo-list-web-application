"""Pydantic-схемы задач: валидация входных данных и сериализация ответов."""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.models.task import TITLE_MAX_LENGTH

# Пробелы по краям обрезаются ДО проверки длины: строка из пробелов станет пустой и будет отклонена.
TaskTitle = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=TITLE_MAX_LENGTH),
]


class TaskStatusFilter(StrEnum):
    """Фильтр списка задач по статусу."""

    ALL = "all"
    ACTIVE = "active"
    COMPLETED = "completed"


class SortOrder(StrEnum):
    """Направление сортировки по дате создания."""

    ASC = "asc"
    DESC = "desc"


class TaskCreate(BaseModel):
    """Данные для создания задачи."""

    title: TaskTitle = Field(description="Название задачи (1–500 символов, без краевых пробелов)")

    model_config = ConfigDict(json_schema_extra={"examples": [{"title": "Изучить FastAPI"}]})


class TaskUpdate(BaseModel):
    """Данные для частичного изменения задачи: обновляются только переданные поля."""

    title: TaskTitle | None = Field(default=None, description="Новое название задачи")
    is_completed: bool | None = Field(default=None, description="Новый статус выполнения")

    model_config = ConfigDict(json_schema_extra={"examples": [{"is_completed": True}]})

    @model_validator(mode="after")
    def _forbid_explicit_null(self) -> Self:
        """Запрещает явный `null`: оба поля в БД обязательны."""
        for field_name in self.model_fields_set:
            if getattr(self, field_name) is None:
                msg = f"{field_name} must not be null"
                raise ValueError(msg)
        return self


class TaskRead(BaseModel):
    """Задача в ответе API."""

    id: uuid.UUID
    title: str
    is_completed: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TaskStats(BaseModel):
    """Сводная статистика по задачам."""

    total: int = Field(ge=0)
    active: int = Field(ge=0)
    completed: int = Field(ge=0)
