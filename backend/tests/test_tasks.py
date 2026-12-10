"""Интеграционные тесты REST API задач (реальная PostgreSQL)."""

import asyncio
import uuid
from datetime import datetime

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

TASKS_URL = "/api/v1/tasks"
MAX_TITLE_LENGTH = 500


async def create_task(client: AsyncClient, title: str = "Купить молоко") -> dict:
    response = await client.post(TASKS_URL, json={"title": title})
    assert response.status_code == 201, response.text
    return response.json()


# --- Получение списка и создание -------------------------------------------------------------


async def test_list_tasks_returns_empty_list(client: AsyncClient) -> None:
    response = await client.get(TASKS_URL)

    assert response.status_code == 200
    assert response.json() == []


async def test_create_task(client: AsyncClient) -> None:
    response = await client.post(TASKS_URL, json={"title": "Изучить FastAPI"})

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Изучить FastAPI"
    assert body["is_completed"] is False
    assert uuid.UUID(body["id"])
    created_at = datetime.fromisoformat(body["created_at"])
    updated_at = datetime.fromisoformat(body["updated_at"])
    assert created_at.tzinfo is not None
    assert updated_at.tzinfo is not None


async def test_create_task_strips_surrounding_whitespace(client: AsyncClient) -> None:
    task = await create_task(client, "   Позвонить маме \n")

    assert task["title"] == "Позвонить маме"


async def test_created_task_is_persisted_and_returned_in_list(client: AsyncClient) -> None:
    created = await create_task(client)

    response = await client.get(TASKS_URL)

    assert response.status_code == 200
    assert response.json() == [created]


async def test_get_task_by_id(client: AsyncClient) -> None:
    created = await create_task(client)

    response = await client.get(f"{TASKS_URL}/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


async def test_get_missing_task_returns_404(client: AsyncClient) -> None:
    response = await client.get(f"{TASKS_URL}/{uuid.uuid4()}")

    assert response.status_code == 404
    assert response.json()["code"] == "task_not_found"


async def test_get_task_with_invalid_id_returns_422(client: AsyncClient) -> None:
    response = await client.get(f"{TASKS_URL}/not-a-uuid")

    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


# --- Валидация названия ----------------------------------------------------------------------


@pytest.mark.parametrize("title", ["", "   ", "\t\n  "])
async def test_create_task_rejects_blank_title(client: AsyncClient, title: str) -> None:
    response = await client.post(TASKS_URL, json={"title": title})

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"
    assert body["errors"][0]["field"] == "title"
    assert (await client.get(TASKS_URL)).json() == []


async def test_create_task_rejects_missing_title(client: AsyncClient) -> None:
    response = await client.post(TASKS_URL, json={})

    assert response.status_code == 422


async def test_create_task_rejects_too_long_title(client: AsyncClient) -> None:
    response = await client.post(TASKS_URL, json={"title": "а" * (MAX_TITLE_LENGTH + 1)})

    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == "title"


async def test_create_task_accepts_title_of_max_length(client: AsyncClient) -> None:
    task = await create_task(client, "а" * MAX_TITLE_LENGTH)

    assert len(task["title"]) == MAX_TITLE_LENGTH


async def test_create_task_rejects_malformed_json(client: AsyncClient) -> None:
    response = await client.post(
        TASKS_URL, content="{broken", headers={"Content-Type": "application/json"}
    )

    assert response.status_code == 422


async def test_database_rejects_blank_title_even_bypassing_api(session: AsyncSession) -> None:
    """Ограничение целостности работает на уровне БД, а не только в Pydantic."""
    with pytest.raises(IntegrityError):
        await session.execute(text("INSERT INTO tasks (title) VALUES ('   ')"))


# --- Изменение -------------------------------------------------------------------------------


async def test_update_task_title(client: AsyncClient) -> None:
    created = await create_task(client)

    response = await client.patch(f"{TASKS_URL}/{created['id']}", json={"title": "  Новое имя "})

    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "Новое имя"
    assert body["is_completed"] is False


async def test_mark_task_completed(client: AsyncClient) -> None:
    created = await create_task(client)

    response = await client.patch(f"{TASKS_URL}/{created['id']}", json={"is_completed": True})

    assert response.status_code == 200
    body = response.json()
    assert body["is_completed"] is True
    assert body["title"] == created["title"]


async def test_return_completed_task_to_active(client: AsyncClient) -> None:
    created = await create_task(client)
    await client.patch(f"{TASKS_URL}/{created['id']}", json={"is_completed": True})

    response = await client.patch(f"{TASKS_URL}/{created['id']}", json={"is_completed": False})

    assert response.status_code == 200
    assert response.json()["is_completed"] is False


async def test_update_persists_changes(client: AsyncClient) -> None:
    created = await create_task(client)
    await client.patch(f"{TASKS_URL}/{created['id']}", json={"is_completed": True})

    response = await client.get(f"{TASKS_URL}/{created['id']}")

    assert response.json()["is_completed"] is True


async def test_update_changes_updated_at_but_not_created_at(client: AsyncClient) -> None:
    created = await create_task(client)
    await asyncio.sleep(0.05)

    response = await client.patch(f"{TASKS_URL}/{created['id']}", json={"is_completed": True})

    body = response.json()
    assert body["created_at"] == created["created_at"]
    assert datetime.fromisoformat(body["updated_at"]) > datetime.fromisoformat(
        created["updated_at"]
    )


async def test_update_can_change_both_fields_at_once(client: AsyncClient) -> None:
    created = await create_task(client)

    response = await client.patch(
        f"{TASKS_URL}/{created['id']}", json={"title": "Обновлено", "is_completed": True}
    )

    body = response.json()
    assert body["title"] == "Обновлено"
    assert body["is_completed"] is True


async def test_update_missing_task_returns_404(client: AsyncClient) -> None:
    response = await client.patch(f"{TASKS_URL}/{uuid.uuid4()}", json={"is_completed": True})

    assert response.status_code == 404
    assert response.json()["code"] == "task_not_found"


async def test_update_with_empty_body_returns_400(client: AsyncClient) -> None:
    created = await create_task(client)

    response = await client.patch(f"{TASKS_URL}/{created['id']}", json={})

    assert response.status_code == 400
    assert response.json()["code"] == "empty_update"


@pytest.mark.parametrize(
    "payload",
    [
        {"title": ""},
        {"title": "   "},
        {"title": None},
        {"is_completed": None},
        {"is_completed": "x"},
    ],
)
async def test_update_rejects_invalid_payload(client: AsyncClient, payload: dict) -> None:
    created = await create_task(client)

    response = await client.patch(f"{TASKS_URL}/{created['id']}", json=payload)

    assert response.status_code == 422
    unchanged = (await client.get(f"{TASKS_URL}/{created['id']}")).json()
    assert unchanged == created


# --- Удаление --------------------------------------------------------------------------------


async def test_delete_task(client: AsyncClient) -> None:
    created = await create_task(client)

    response = await client.delete(f"{TASKS_URL}/{created['id']}")

    assert response.status_code == 204
    assert response.content == b""
    assert (await client.get(f"{TASKS_URL}/{created['id']}")).status_code == 404
    assert (await client.get(TASKS_URL)).json() == []


async def test_delete_missing_task_returns_404(client: AsyncClient) -> None:
    response = await client.delete(f"{TASKS_URL}/{uuid.uuid4()}")

    assert response.status_code == 404
    assert response.json()["code"] == "task_not_found"


async def test_delete_twice_returns_404_on_second_call(client: AsyncClient) -> None:
    created = await create_task(client)
    await client.delete(f"{TASKS_URL}/{created['id']}")

    response = await client.delete(f"{TASKS_URL}/{created['id']}")

    assert response.status_code == 404


# --- Фильтрация, сортировка, статистика ------------------------------------------------------


async def seed_mixed_tasks(client: AsyncClient) -> dict[str, dict]:
    first = await create_task(client, "Первая")
    second = await create_task(client, "Вторая")
    third = await create_task(client, "Третья")
    second = (await client.patch(f"{TASKS_URL}/{second['id']}", json={"is_completed": True})).json()
    return {"first": first, "second": second, "third": third}


async def test_filter_by_status(client: AsyncClient) -> None:
    tasks = await seed_mixed_tasks(client)

    all_titles = [t["title"] for t in (await client.get(TASKS_URL)).json()]
    active = (await client.get(TASKS_URL, params={"status": "active"})).json()
    completed = (await client.get(TASKS_URL, params={"status": "completed"})).json()
    explicit_all = (await client.get(TASKS_URL, params={"status": "all"})).json()

    assert len(all_titles) == 3
    assert len(explicit_all) == 3
    assert {t["id"] for t in active} == {tasks["first"]["id"], tasks["third"]["id"]}
    assert all(t["is_completed"] is False for t in active)
    assert [t["id"] for t in completed] == [tasks["second"]["id"]]
    assert all(t["is_completed"] is True for t in completed)


async def test_filter_rejects_unknown_status(client: AsyncClient) -> None:
    response = await client.get(TASKS_URL, params={"status": "archived"})

    assert response.status_code == 422


async def test_tasks_sorted_by_created_at_newest_first_by_default(client: AsyncClient) -> None:
    await seed_mixed_tasks(client)

    titles = [t["title"] for t in (await client.get(TASKS_URL)).json()]

    assert titles == ["Третья", "Вторая", "Первая"]


async def test_tasks_can_be_sorted_oldest_first(client: AsyncClient) -> None:
    await seed_mixed_tasks(client)

    response = await client.get(TASKS_URL, params={"order": "asc"})

    assert [t["title"] for t in response.json()] == ["Первая", "Вторая", "Третья"]


async def test_filter_and_sort_can_be_combined(client: AsyncClient) -> None:
    await seed_mixed_tasks(client)

    response = await client.get(TASKS_URL, params={"status": "active", "order": "asc"})

    assert [t["title"] for t in response.json()] == ["Первая", "Третья"]


async def test_stats_reflect_current_state(client: AsyncClient) -> None:
    empty = await client.get(f"{TASKS_URL}/stats")
    assert empty.json() == {"total": 0, "active": 0, "completed": 0}

    await seed_mixed_tasks(client)

    response = await client.get(f"{TASKS_URL}/stats")
    assert response.status_code == 200
    assert response.json() == {"total": 3, "active": 2, "completed": 1}
