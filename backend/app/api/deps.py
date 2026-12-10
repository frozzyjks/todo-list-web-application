"""Общие зависимости API."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.services.task import TaskService

SessionDep = Annotated[AsyncSession, Depends(get_session)]


def get_task_service(session: SessionDep) -> TaskService:
    """Создаёт сервис задач поверх сессии текущего запроса."""
    return TaskService(session)


TaskServiceDep = Annotated[TaskService, Depends(get_task_service)]
