"""HTTP-эндпоинты задач."""

import uuid
from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.api.deps import TaskServiceDep
from app.core.exceptions import ErrorResponse
from app.models.task import Task
from app.schemas.task import (
    SortOrder,
    TaskCreate,
    TaskRead,
    TaskStats,
    TaskStatusFilter,
    TaskUpdate,
)

router = APIRouter(prefix="/tasks", tags=["tasks"])

NOT_FOUND_RESPONSE = {
    status.HTTP_404_NOT_FOUND: {"model": ErrorResponse, "description": "Not found"}
}


@router.get(
    "",
    response_model=list[TaskRead],
    summary="List tasks",
)
async def list_tasks(
    service: TaskServiceDep,
    status_filter: Annotated[
        TaskStatusFilter,
        Query(alias="status", description="Filter by completion status"),
    ] = TaskStatusFilter.ALL,
    order: Annotated[
        SortOrder,
        Query(description="Sort direction by creation date"),
    ] = SortOrder.DESC,
) -> Sequence[Task]:
    """Return tasks filtered by status and sorted by creation date (newest first by default)."""
    return await service.list_tasks(status=status_filter, order=order)


@router.get(
    "/stats",
    response_model=TaskStats,
    summary="Get task statistics",
)
async def get_task_stats(service: TaskServiceDep) -> TaskStats:
    """Return the total, active and completed task counts."""
    return await service.get_stats()


@router.post(
    "",
    response_model=TaskRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a task",
)
async def create_task(data: TaskCreate, service: TaskServiceDep) -> Task:
    """Create a new active task."""
    return await service.create_task(data)


@router.get(
    "/{task_id}",
    response_model=TaskRead,
    responses=NOT_FOUND_RESPONSE,
    summary="Get a task",
)
async def get_task(task_id: uuid.UUID, service: TaskServiceDep) -> Task:
    """Return a single task by its identifier."""
    return await service.get_task(task_id)


@router.patch(
    "/{task_id}",
    response_model=TaskRead,
    responses={
        **NOT_FOUND_RESPONSE,
        status.HTTP_400_BAD_REQUEST: {
            "model": ErrorResponse,
            "description": "No fields to update were provided",
        },
    },
    summary="Update a task",
)
async def update_task(task_id: uuid.UUID, data: TaskUpdate, service: TaskServiceDep) -> Task:
    """Update only the fields present in the request body."""
    return await service.update_task(task_id, data)


@router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=NOT_FOUND_RESPONSE,
    summary="Delete a task",
)
async def delete_task(task_id: uuid.UUID, service: TaskServiceDep) -> Response:
    """Delete a task permanently."""
    await service.delete_task(task_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
