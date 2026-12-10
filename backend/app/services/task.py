"""Бизнес-логика работы с задачами."""

import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import EmptyUpdateError, TaskNotFoundError
from app.models.task import Task
from app.schemas.task import (
    SortOrder,
    TaskCreate,
    TaskStats,
    TaskStatusFilter,
    TaskUpdate,
)


class TaskService:
    """Операции над задачами в рамках одной сессии БД."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_tasks(
        self,
        status: TaskStatusFilter = TaskStatusFilter.ALL,
        order: SortOrder = SortOrder.DESC,
    ) -> Sequence[Task]:
        """Возвращает задачи с фильтром по статусу, отсортированные по дате создания."""
        statement = select(Task)
        if status is TaskStatusFilter.ACTIVE:
            statement = statement.where(Task.is_completed.is_(False))
        elif status is TaskStatusFilter.COMPLETED:
            statement = statement.where(Task.is_completed.is_(True))

        # `id` — детерминированный tie-breaker для задач с одинаковым created_at.
        if order is SortOrder.ASC:
            statement = statement.order_by(Task.created_at.asc(), Task.id.asc())
        else:
            statement = statement.order_by(Task.created_at.desc(), Task.id.desc())

        result = await self._session.scalars(statement)
        return result.all()

    async def get_stats(self) -> TaskStats:
        """Считает общее число, активные и выполненные задачи одним запросом."""
        statement = select(
            func.count(Task.id),
            func.count(Task.id).filter(Task.is_completed.is_(False)),
            func.count(Task.id).filter(Task.is_completed.is_(True)),
        )
        total, active, completed = (await self._session.execute(statement)).one()
        return TaskStats(total=total, active=active, completed=completed)

    async def get_task(self, task_id: uuid.UUID) -> Task:
        """Возвращает задачу или выбрасывает `TaskNotFoundError`."""
        task = await self._session.get(Task, task_id)
        if task is None:
            raise TaskNotFoundError(task_id)
        return task

    async def create_task(self, data: TaskCreate) -> Task:
        """Создаёт задачу."""
        task = Task(title=data.title)
        self._session.add(task)
        await self._session.commit()
        # Подтягиваем значения, сгенерированные БД (created_at, updated_at, is_completed).
        await self._session.refresh(task)
        return task

    async def update_task(self, task_id: uuid.UUID, data: TaskUpdate) -> Task:
        """Частично изменяет задачу: применяются только переданные поля."""
        changes = data.model_dump(exclude_unset=True)
        if not changes:
            raise EmptyUpdateError

        task = await self.get_task(task_id)
        for field_name, value in changes.items():
            setattr(task, field_name, value)

        await self._session.commit()
        await self._session.refresh(task)
        return task

    async def delete_task(self, task_id: uuid.UUID) -> None:
        """Удаляет задачу или выбрасывает `TaskNotFoundError`."""
        task = await self.get_task(task_id)
        await self._session.delete(task)
        await self._session.commit()
