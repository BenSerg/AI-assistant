# Marketplace AI Assistant
## AI-Ассистент поддержки учебного маркетплейса
Ассистент подбирает товары, проверяет статус заказов, ищет ответы в базе знаний и регистрирует обращения к оператору. Отдельный API извлекает характеристики товара из свободного описания.

**Python 3.14 · FastAPI · OpenAI Responses API · PostgreSQL + pgvector · Redis**

[Быстрый старт](#быстрый-старт) · [Примеры API](#примеры-api) · [Тесты и CI](#тесты-и-ci) · [Архитектура](docs/architecture.md)

## Схема работы

```mermaid
flowchart LR
    User["Клиент"] --> API["FastAPI"]
    API -->|POST /chat| Agent["Агент поддержки"]
    API -->|POST /extract| Extract["Извлечение характеристик"]
    Agent <--> Model["OpenAI Responses API"]
    Extract --> Model
    Agent <--> Redis[("Redis · сессии")]
    Agent --> Tools["Диспетчер инструментов"]
    Tools --> Catalog["Демо-каталог и заказы"]
    Tools --> Tickets["Обращения к оператору"]
    Tools --> Search["Поиск по базе знаний"]
    Search --> Embeddings["OpenAI Embeddings API"]
    Search --> DB[("PostgreSQL · pgvector")]
```

В демо API использует покупателя `C001`. Каталог и заказы берутся из JSON, а обращения к оператору хранятся в памяти процесса.

## Быстрый старт

Понадобятся Python 3.14, Docker с Compose v2 или новее и ключ OpenAI API. Команды выполняются из корня проекта.

### Окружение Python

**Windows PowerShell**

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\Activate.ps1
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Проверьте, что `python --version` показывает `3.14.x`. Если PowerShell блокирует активацию, в командах ниже подставьте `./.venv/Scripts/python.exe` вместо `python`.

**macOS / Linux**

```bash
python3.14 -m venv .venv
source .venv/bin/activate
[ -e .env ] || cp .env.example .env
```

```bash
python -m pip install -r requirements.txt
```

### Настройки и запуск

Укажите свой ключ в `OPENAI_API_KEY` в локальном `.env`. Остальные значения в [шаблоне](.env.example) подходят для примеров ниже.

| Переменная | Назначение |
| --- | --- |
| `OPENAI_API_KEY` | Ключ OpenAI API |
| `OPENAI_MODEL` | Модель для чата и структурированного извлечения |
| `EMBEDDING_MODEL` | Одна модель для индексации документов и поиска |
| `DATABASE_URL` | DSN PostgreSQL с расширением `vector` |
| `REDIS_URL` | Подключение к Redis |
| `SESSION_TTL` | Срок жизни сессии в секундах |
| `OPENAI_BASE_URL` | Необязательный адрес API для OpenAI SDK |

```bash
docker compose up -d --wait
python -m scripts.index_knowledge
python -m uvicorn app.main:app --reload
```

Команда индексации заполняет базу знаний и нужна для вопросов о правилах маркетплейса. Чат с каталогом и `/extract` можно проверить сразу после запуска API. При первом запуске PostgreSQL применяет [схему](db/init.sql) автоматически. Если том был создан до добавления схемы, примените её через `docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U marketplace -d marketplace -f /docker-entrypoint-initdb.d/01-knowledge.sql`.

## Примеры API

Откройте [Swagger UI](http://127.0.0.1:8000/docs) и используйте **Try it out**. Для проверки запущенного API откройте [`GET /health`](http://127.0.0.1:8000/health). Сервер вернёт `{"status":"OK"}`.

### `POST /chat`

```json
{
  "session_id": "demo-001",
  "message": "Найди наушники до 4000 рублей"
}
```

Ответ содержит `session_id`, текст `answer` и `status` (`active` или `handed_off`). Отправьте ещё один запрос с тем же `session_id`, например «А сколько их осталось в наличии?». Для проверки базы знаний спросите «Какой срок возврата товара?». Команда `python -m scripts.agent_check` проверяет двухшаговый диалог через запущенный API.

### `POST /extract`

```json
{
  "description": "Новые чёрные наушники Sony WH-CH520, цена 3490 рублей"
}
```

Ответ содержит `category`, `brand`, `model`, `storage_gb`, `color`, `condition` и `price_rub`. Неизвестные характеристики возвращаются как `null`.

## Тесты и CI

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

[GitHub Actions](.github/workflows/tests.yml) запускает этот набор на Python 3.14 после `push`, для `pull_request` и вручную через вкладку **Actions**. Тесты используют демо-данные и подменяют внешние сервисы. Для них достаточно Python и тестовых зависимостей.

Для оценки качества извлечения выполните `python -m evals.run_evals`. Скрипт отправляет запросы в OpenAI API, сравнивает два промпта по [размеченному датасету](evals/dataset.json) и сохраняет локальный отчёт в `evals/results.json`.

## Структура проекта

| Путь | Содержимое |
| --- | --- |
| [`app/`](app/) | API, агент, инструменты, поиск и хранилища |
| [`app/data/`](app/data/) | Демо-каталог, заказы и документы базы знаний |
| [`db/`](db/) | Схема PostgreSQL |
| [`scripts/`](scripts/) | Индексация документов и ручные проверки |
| [`tests/`](tests/) | Автотесты диспетчера и инструментов |
| [`evals/`](evals/) | Датасет и оценка извлечения характеристик |
| [`docs/architecture.md`](docs/architecture.md) | Схемы диалога, индексации и извлечения |
