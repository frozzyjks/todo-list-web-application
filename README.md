# Todo List

Полноценное клиент-серверное веб-приложение для управления личными задачами:
**FastAPI + PostgreSQL** на backend и **React + TypeScript** на frontend.
Все данные хранятся в PostgreSQL; frontend общается с backend исключительно через REST API.

| | |
|---|---|
| **GitHub** | <https://github.com/frozzyjks/todo-list-web-application> |
| **Работающий сайт (Vercel)** | <https://todo-list-web-applicationn-cwcp.vercel.app> |
| **Backend API** | <https://todo-api-tutz.onrender.com> |
| **Swagger** | <https://todo-api-tutz.onrender.com/docs> |
| **Health** | <https://todo-api-tutz.onrender.com/health> |

> Backend работает на бесплатном тарифе Render: после ~15 минут простоя сервис «засыпает», и первый
> запрос может идти 30–60 секунд. Если при первом открытии сайта видна ошибка загрузки — подождите
> минуту и нажмите «Повторить».

## Содержание

- [Возможности](#возможности)
- [Технологический стек](#технологический-стек)
- [Архитектура](#архитектура)
- [Структура каталогов](#структура-каталогов)
- [Запуск через Docker Compose](#запуск-через-docker-compose)
- [Локальный запуск без Docker](#локальный-запуск-без-docker)
- [Переменные окружения](#переменные-окружения)
- [Миграции](#миграции)
- [Тесты и проверка качества](#тесты-и-проверка-качества)
- [REST API](#rest-api)
- [Безопасность и production-подготовка](#безопасность-и-production-подготовка)
- [Деплой](#деплой)
- [Публикация на GitHub](#публикация-на-github)
- [AI-инструменты](#ai-инструменты)

## Возможности

- Добавление, удаление задач и **переименование** (inline-редактирование).
- Отметка задачи выполненной и **возврат в активные**.
- Фильтры «Все / Активные / Выполненные» — фильтрация выполняется на сервере (`?status=`).
- Статистика (всего / активные / выполнено) и индикатор прогресса.
- Данные постоянно хранятся в PostgreSQL и восстанавливаются после перезагрузки страницы.
- Интерфейс не показывает «успех», пока сервер не подтвердил операцию: после каждой мутации
  список и статистика перезапрашиваются с сервера.
- Состояния интерфейса: загрузка, пустой список, пустой фильтр, ошибка соединения (с кнопкой
  «Повторить»), ошибка операции. Таймаут запросов — 10 с, бесконечной загрузки нет.
- Адаптивная вёрстка (проверена на ширине 390 px), hover/focus-состояния, `prefers-reduced-motion`.

## Технологический стек

**Backend:** Python 3.12+, FastAPI, Pydantic v2 + pydantic-settings, SQLAlchemy 2.0 (async), asyncpg,
Alembic, PostgreSQL 16, Pytest + pytest-asyncio + HTTPX, Ruff.

**Frontend:** React 19, TypeScript (strict), Vite, Axios, Lucide React, CSS Modules; тесты — Vitest +
Testing Library. React Router не используется — в приложении один экран.

**Инфраструктура:** Docker, Docker Compose, nginx (раздача статики), GitHub Actions (CI),
Vercel (frontend), Render (backend + managed PostgreSQL).

## Архитектура

```
┌────────────┐   HTTPS / JSON    ┌──────────────────────────┐   asyncpg   ┌────────────┐
│  Браузер   │ ────────────────▶ │  FastAPI (backend)       │ ──────────▶ │ PostgreSQL │
│ React SPA  │ ◀──────────────── │  endpoints → services →  │ ◀────────── │            │
└────────────┘   REST /api/v1    │  SQLAlchemy models       │             └────────────┘
                                 └──────────────────────────┘
```

Backend разделён на слои с чёткой ответственностью, без избыточных абстракций (репозиториев нет —
сервис работает с `AsyncSession` напрямую):

| Слой | Каталог | Ответственность |
|---|---|---|
| API | `app/api` | HTTP: маршруты, коды ответов, параметры запроса |
| Schemas | `app/schemas` | Валидация входных данных и сериализация ответов (Pydantic v2) |
| Services | `app/services` | Бизнес-логика (`TaskService`) |
| Models | `app/models` | SQLAlchemy-модели и ограничения БД |
| DB | `app/db` | Движок, фабрика сессий, `get_session` |
| Core | `app/core` | Конфигурация, исключения и их преобразование в HTTP-ответы |

Frontend:

| Слой | Каталог | Ответственность |
|---|---|---|
| Services | `src/services` | Весь HTTP-код (Axios), нормализация ошибок в `ApiError` |
| Hooks | `src/hooks` | `useTasks` — состояние, загрузка, мутации, гонки запросов |
| Components | `src/components` | Презентационные компоненты |
| Types | `src/types` | Типизированные контракты API |

Ключевые решения:

- **Источник истины — сервер.** Нет оптимистичных обновлений: после операции список и статистика
  перезапрашиваются. Устаревшие ответы при быстрой смене фильтра отменяются через `AbortController`.
- **Целостность на уровне БД:** `CHECK (char_length(btrim(title)) > 0)`, `VARCHAR(500)`, `NOT NULL`,
  UUID-ключ, `timestamptz` для времени (всё хранится и отдаётся в UTC).
- **Индексы:** `(is_completed, created_at)` — для фильтра по статусу с сортировкой, `(created_at)` —
  для списка «Все».
- **`updated_at`** обновляется автоматически (`onupdate=now()`), `created_at` не меняется.
- **Единый формат ошибок:** `{"detail": "...", "code": "...", "errors": [...]}`. Traceback и сведения
  о БД клиенту не отдаются.
- **Миграции не запускаются из приложения** — только отдельным шагом (см. [Миграции](#миграции)).

## Структура каталогов

```
todo-list/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── deps.py                # зависимости (сессия, сервис)
│   │   │   └── v1/
│   │   │       ├── endpoints/tasks.py # эндпоинты задач
│   │   │       └── router.py
│   │   ├── core/{config.py,exceptions.py}
│   │   ├── db/{base.py,session.py}
│   │   ├── models/task.py
│   │   ├── schemas/task.py
│   │   ├── services/task.py
│   │   └── main.py                    # фабрика приложения, CORS, /health
│   ├── migrations/                    # Alembic (async env.py) + versions/
│   ├── tests/{conftest.py,test_tasks.py,test_system.py}
│   ├── alembic.ini
│   ├── pyproject.toml                 # зависимости + настройки pytest/ruff
│   ├── Dockerfile
│   └── .env.example
├── frontend/
│   ├── src/{components,hooks,services,types,styles,test}/
│   ├── public/
│   ├── package.json, vite.config.ts, tsconfig.json
│   ├── nginx.conf, Dockerfile, vercel.json
│   └── .env.example
├── .github/workflows/ci.yml           # ruff + pytest + vitest + build
├── docker-compose.yml
├── render.yaml                        # Render Blueprint (backend + PostgreSQL)
├── .env.example
└── README.md
```

## Запуск через Docker Compose

Требуется Docker с Compose v2.

```bash
docker compose up --build
```

Эта одна команда работает «из коробки» (для локальной разработки заданы значения по умолчанию).
Чтобы задать свои пароль и порты, скопируйте `.env.example`:

```bash
cp .env.example .env   # и отредактируйте значения
docker compose up --build
```

После старта:

| Сервис | Адрес |
|---|---|
| Приложение (frontend) | <http://localhost:3000> |
| API | <http://localhost:8000/api/v1/tasks> |
| Swagger UI | <http://localhost:8000/docs> |
| Health | <http://localhost:8000/health> |

Как устроен запуск:

1. `db` (PostgreSQL 16) стартует с volume `postgres_data` и healthcheck `pg_isready`.
2. `migrate` — одноразовый контейнер: дожидается `db: healthy`, выполняет `alembic upgrade head` и
   завершается. Он запускается ровно один раз, поэтому конкурентных миграций нет.
3. `backend` стартует только после `migrate: service_completed_successfully` и `db: healthy`;
   имеет собственный healthcheck на `/health`.
4. `frontend` (nginx без root) стартует после `backend: healthy`.

Все сервисы находятся во внутренней сети `internal`; наружу опубликованы только порты frontend и
backend (браузеру нужен прямой доступ к API). Backend и frontend работают от непривилегированных
пользователей. Данные БД сохраняются между перезапусками; полный сброс — `docker compose down -v`.

> Если пароль БД содержит спецсимволы (`@`, `:`, `/`), используйте только буквы и цифры, иначе
> `DATABASE_URL` придётся URL-кодировать.

## Локальный запуск без Docker

Требования: Python 3.12+, Node.js 20+, PostgreSQL 14+ (проще всего — в контейнере).

**1. База данных**

```bash
docker run -d --name todo-pg -p 5433:5432 \
  -e POSTGRES_USER=todo -e POSTGRES_PASSWORD=todo -e POSTGRES_DB=todo \
  postgres:16-alpine
docker exec todo-pg createdb -U todo todo_test    # отдельная БД для тестов
```

Порт `5433` выбран, чтобы не конфликтовать с PostgreSQL, уже установленным на машине (он обычно
занимает `5432`). Соответственно используйте `localhost:5433` в `DATABASE_URL` (`backend/.env`) и
`TEST_DATABASE_URL`:

```bash
export TEST_DATABASE_URL=postgresql+asyncpg://todo:todo@localhost:5433/todo_test
```

Если вы используете собственный PostgreSQL, создайте роль и базы вручную:
`createuser todo --pwprompt && createdb -O todo todo && createdb -O todo todo_test`.

**2. Backend**

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env                 # при необходимости поправьте DATABASE_URL
alembic upgrade head                 # применить миграции
uvicorn app.main:app --reload        # http://localhost:8000
```

**3. Frontend**

```bash
cd frontend
npm install
cp .env.example .env                 # VITE_API_URL=http://localhost:8000
npm run dev                          # http://localhost:5173
```

## Переменные окружения

### Backend (`backend/.env`)

| Переменная | Описание | Пример / по умолчанию |
|---|---|---|
| `DATABASE_URL` | Строка подключения к PostgreSQL. Подходит `postgresql://…` и `postgres://…` — драйвер `asyncpg` и параметр `sslmode` преобразуются автоматически | `postgresql+asyncpg://todo:todo@localhost:5433/todo` |
| `CORS_ORIGINS` | Разрешённые origin'ы через запятую (без завершающего `/`). В production `*` запрещён — приложение не запустится | `http://localhost:5173,http://localhost:3000` |
| `ENVIRONMENT` | `development` / `production` / `test` | `development` |
| `APP_NAME` | Название приложения (заголовок Swagger) | `Todo List API` |
| `LOG_LEVEL` | Уровень логирования | `INFO` |
| `DB_POOL_SIZE`, `DB_MAX_OVERFLOW` | Параметры пула соединений | `5`, `5` |
| `TEST_DATABASE_URL` | Только для тестов. Имя БД **должно** заканчиваться на `_test` | `postgresql+asyncpg://todo:todo@localhost:5433/todo_test` |

### Frontend (`frontend/.env`)

| Переменная | Описание |
|---|---|
| `VITE_API_URL` | Базовый URL backend без `/api/v1` и без завершающего `/`. Вшивается в сборку |

### Docker Compose (корневой `.env`)

`POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `ENVIRONMENT`, `CORS_ORIGINS`, `APP_NAME`,
`VITE_API_URL`, `BACKEND_PORT`, `FRONTEND_PORT` — см. [`.env.example`](.env.example).

Файлы `.env` игнорируются Git; в репозитории лежат только `.env.example` без секретов.

## Миграции

Схема БД создаётся **только** миграциями Alembic (`Base.metadata.create_all()` не используется).
`migrations/env.py` работает через асинхронный движок (asyncpg) и берёт URL из `DATABASE_URL`.

```bash
cd backend
alembic upgrade head                                   # применить все миграции
alembic downgrade -1                                   # откатить последнюю
alembic revision --autogenerate -m "describe change"   # создать новую миграцию
alembic check                                          # убедиться, что модели и схема не расходятся
alembic upgrade head --sql                             # показать SQL без выполнения
```

Миграции не запускаются при старте приложения, чтобы несколько экземпляров backend не мигрировали
одновременно: в Docker Compose это отдельный сервис `migrate`, на Render — шаг перед запуском
(см. [Деплой](#деплой)).

## Тесты и проверка качества

### Backend

Тесты работают с **реальной PostgreSQL** в отдельной БД. Перед запуском схема пересоздаётся
миграциями (`downgrade base` → `upgrade head`), то есть тесты заодно проверяют миграции. Если имя
БД не заканчивается на `_test`, тесты отказываются запускаться — данные разработки и production
затронуть невозможно.

```bash
cd backend
# БД todo_test должна существовать (см. «Локальный запуск»)
pytest                                    # использует TEST_DATABASE_URL или localhost:5433/todo_test
TEST_DATABASE_URL=postgresql+asyncpg://user:pass@host:5432/mydb_test pytest
ruff check . && ruff format --check .
```

Покрыто (55 тестов): пустой список; создание; получение по id; пустое название, название из
пробелов, `null`, отсутствие поля; ограничение длины (500/501); изменение названия; отметка
выполненной и возврат в активные; `updated_at`/`created_at`; пустой PATCH (400);
невалидный payload; удаление; 404 для несуществующей задачи (GET/PATCH/DELETE); фильтрация и
сортировка; статистика; ограничение на уровне БД; `/health` (в т. ч. при недоступной БД → 503);
отсутствие утечки секретов в ответах 500/503; CORS (разрешённый и чужой origin, CORS-заголовки на
ответе 500); OpenAPI и Swagger; валидация конфигурации (нормализация `DATABASE_URL`, запрет `*` в production).

### Frontend

```bash
cd frontend
npm test            # Vitest + Testing Library (12 тестов)
npm run typecheck   # tsc --noEmit
npm run build       # проверка типов + production-сборка
```

Тесты интерфейса мокируют только слой `services/tasksApi` in-memory реализацией контракта API
и проверяют пользовательские сценарии: загрузка, пустые состояния, добавление, отметка/возврат,
удаление с подтверждением, переименование, фильтры, ошибка соединения и «Повторить», ошибка
операции без ложного «успеха», сохранение введённого текста при ошибке.

### CI

[`.github/workflows/ci.yml`](.github/workflows/ci.yml): ruff, pytest (с сервисом PostgreSQL),
vitest и production-сборка frontend.

## REST API

Интерактивная документация: **Swagger UI — `/docs`**, ReDoc — `/redoc`, OpenAPI — `/openapi.json`.

| Метод | Путь | Описание | Успех |
|---|---|---|---|
| `GET` | `/api/v1/tasks?status=all\|active\|completed&order=asc\|desc` | Список задач (по умолчанию новые сверху) | 200 |
| `GET` | `/api/v1/tasks/stats` | Количество: всего / активные / выполненные | 200 |
| `POST` | `/api/v1/tasks` | Создать задачу | 201 |
| `GET` | `/api/v1/tasks/{id}` | Получить задачу | 200 |
| `PATCH` | `/api/v1/tasks/{id}` | Изменить `title` и/или `is_completed` (только переданные поля) | 200 |
| `DELETE` | `/api/v1/tasks/{id}` | Удалить задачу | 204 |
| `GET` | `/health` | Состояние сервиса и БД | 200 / 503 |

Коды ошибок: `400` — пустой PATCH; `404` — задача не найдена; `422` — ошибка валидации;
`503` — БД недоступна; `500` — внутренняя ошибка (без подробностей).

### Примеры

Создание задачи:

```bash
curl -X POST http://localhost:8000/api/v1/tasks \
  -H "Content-Type: application/json" \
  -d '{"title": "Изучить FastAPI"}'
```

```json
{
  "id": "4b043782-5558-4b76-bef7-264bd35341ad",
  "title": "Изучить FastAPI",
  "is_completed": false,
  "created_at": "2026-12-10T12:39:51.056932Z",
  "updated_at": "2026-12-10T12:39:51.056932Z"
}
```

Отметка выполненной (и возврат в активные — `{"is_completed": false}`):

```bash
curl -X PATCH http://localhost:8000/api/v1/tasks/4b043782-5558-4b76-bef7-264bd35341ad \
  -H "Content-Type: application/json" \
  -d '{"is_completed": true}'
```

```json
{
  "id": "4b043782-5558-4b76-bef7-264bd35341ad",
  "title": "Изучить FastAPI",
  "is_completed": true,
  "created_at": "2026-12-10T12:39:51.056932Z",
  "updated_at": "2026-12-10T12:39:51.074111Z"
}
```

Список выполненных и статистика:

```bash
curl "http://localhost:8000/api/v1/tasks?status=completed&order=asc"
curl http://localhost:8000/api/v1/tasks/stats      # {"total":1,"active":0,"completed":1}
```

Удаление: `curl -X DELETE http://localhost:8000/api/v1/tasks/<id>` → `204 No Content`.

Ошибка валидации (`422`):

```bash
curl -X POST http://localhost:8000/api/v1/tasks -H "Content-Type: application/json" -d '{"title": "   "}'
```

```json
{
  "detail": "Request validation failed",
  "code": "validation_error",
  "errors": [{"field": "title", "message": "String should have at least 1 character"}]
}
```

Задача не найдена (`404`): `{"detail": "Task 1b0c… not found", "code": "task_not_found"}`.

## Безопасность и production-подготовка

- Конфигурация — только из переменных окружения (pydantic-settings); секретов в коде и Dockerfile нет.
- CORS — явный список origin'ов, методы и заголовки ограничены; в `ENVIRONMENT=production`
  `*` и пустой список отклоняются при старте. Cookie/credentials не используются.
- Все запросы к БД — через SQLAlchemy (параметризованные); сессия закрывается в `get_session`,
  при ошибке транзакция откатывается.
- Валидация входных данных Pydantic v2 + ограничения на уровне БД.
- Ошибки: единый формат, без traceback/деталей БД; недоступная БД → `503`; middleware гарантирует,
  что даже ответ `500` содержит CORS-заголовки (браузер покажет реальную ошибку, а не «CORS error»).
- `/health` проверяет соединение с БД (`SELECT 1`) и возвращает `503` при её недоступности.
- Пул соединений с `pool_pre_ping` и таймаутами — переживает рестарты БД.
- Docker: многоэтапные образы, непривилегированные пользователи, `.dockerignore`, healthchecks.
- Миграции не выполняются автоматически из каждого экземпляра приложения.

Что сознательно не делалось: аутентификация и многопользовательность (в ТЗ — личный список без
пользователей, поэтому все задачи общие для всех посетителей публичного деплоя), пагинация (для
личного списка избыточна), rate limiting (лучше на уровне платформы/прокси).

## Деплой

Схема: **Vercel** (frontend) → **Render** (backend) → **Render PostgreSQL** (managed).
Порядок важен: backend нужен `CORS_ORIGINS` (URL frontend), а frontend — `VITE_API_URL` (URL backend).

### 1. Backend + PostgreSQL на Render

Вариант A — Blueprint (рекомендуется): Render Dashboard → **New → Blueprint** → выберите репозиторий.
Будет использован [`render.yaml`](render.yaml): создаст managed PostgreSQL `todo-db` и web-сервис
`todo-api` (Root Directory `backend`). Когда Render запросит `CORS_ORIGINS`, укажите URL frontend
(`https://<your-app>.vercel.app`; на первом шаге можно временно указать любой, затем обновить).

Вариант B — вручную: создайте PostgreSQL (Dashboard → New → PostgreSQL), затем Web Service:

| Параметр | Значение |
|---|---|
| Root Directory | `backend` |
| Runtime | Python 3 (`PYTHON_VERSION=3.12.8`) |
| Build Command | `pip install .` |
| Start Command | `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips='*'` |
| Health Check Path | `/health` |

> **Регион БД и сервиса должен совпадать.** Internal Database URL (`dpg-…-a`) работает только внутри
> одного региона Render. Если БД в Oregon, а сервис во Frankfurt, миграции падают с
> `socket.gaierror: [Errno -2] Name or service not known`. Создавайте оба ресурса в одном регионе
> (в `render.yaml` это `frankfurt`).

Переменные окружения: `DATABASE_URL` (Internal Database URL созданной БД — `postgresql://…`
подходит как есть), `CORS_ORIGINS` (URL frontend), `ENVIRONMENT=production`, `APP_NAME`.

Миграции выполняются в Start Command перед запуском сервера — это безопасно, пока у сервиса один
экземпляр. При масштабировании на несколько экземпляров перенесите `alembic upgrade head` в
**Pre-Deploy Command** (платные планы), а в Start Command оставьте только `uvicorn`.

> Free-тариф Render: сервис «засыпает» после простоя (первый запрос ~30–60 с), а бесплатная БД
> имеет ограниченный срок жизни — для постоянного использования выберите платный план или другой
> managed PostgreSQL (Neon, Supabase, Railway): достаточно подставить его URL в `DATABASE_URL`.

### 2. Frontend на Vercel

Dashboard → **Add New → Project** → импортируйте репозиторий и задайте:

| Параметр | Значение |
|---|---|
| Root Directory | `frontend` |
| Framework Preset | Vite |
| Build Command | `npm run build` |
| Output Directory | `dist` |
| Environment Variable | `VITE_API_URL` = `https://<your-backend>.onrender.com` |

(или CLI: `cd frontend && npx vercel --prod`, затем `vercel env add VITE_API_URL production`).
После получения URL frontend обновите `CORS_ORIGINS` на backend.

### 3. Проверка после деплоя

```bash
API=https://<your-backend>.onrender.com
curl -s $API/health                       # {"status":"ok","database":"ok"}
curl -sI $API/docs | head -1              # HTTP/2 200
curl -s -i -H "Origin: https://<your-app>.vercel.app" $API/api/v1/tasks | grep -i access-control-allow-origin
```

Затем на сайте: создайте задачу → отметьте выполненной → удалите → перезагрузите страницу и убедитесь,
что состояние сохранилось.

**Статус:** frontend (Vercel), backend и PostgreSQL (Render) развёрнуты, ссылки — в начале README.
Работа production-окружения проверена запросами к реальному API: preflight/CORS с домена Vercel,
`POST` → `PATCH` → `GET ?status=completed` → `DELETE` → `404` на удалённую задачу, `422` на пустой
заголовок, `/health` (`database: ok`) и `/docs`.

## Публикация на GitHub

```bash
cd todo-list
git init -b main                 # если репозиторий ещё не инициализирован
git add . && git status          # убедитесь, что нет .env и node_modules
git commit -m "Initial commit"

# Через GitHub CLI:
gh auth login
gh repo create todo-list --public --source=. --remote=origin --push

# Либо вручную: создайте пустой публичный репозиторий todo-list на github.com, затем
git remote add origin git@github.com:<your-user>/todo-list.git
git push -u origin main
```

## AI-инструменты

Приложение разработано с использованием AI-ассистента: агентный режим среды **Grok Build**
(языковая модель Claude Sonnet 5.5). ИИ использовался для проектирования архитектуры, написания
backend/frontend-кода, тестов, Docker-конфигурации и этого README, а также для запуска команд,
отладки и проверки результата (pytest, vitest, tsc, ruff, docker compose, ручная проверка в браузере).
Результаты проверялись запуском: в README указаны только те проверки, которые действительно выполнялись.
