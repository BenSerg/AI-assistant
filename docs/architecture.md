# Архитектура Marketplace AI Assistant

[← Запуск и примеры API](../README.md)

## Диалог с инструментами

```mermaid
sequenceDiagram
    participant U as Клиент
    participant A as FastAPI /chat
    participant R as Redis
    participant M as OpenAI Responses API
    participant T as Диспетчер

    U->>A: session_id + message
    A->>R: Загрузить или создать сессию
    alt Сессия передана оператору
        A-->>U: Статус handed_off
    else Активная сессия
        A->>M: Сообщение, previous_response_id и схемы инструментов
        loop Пока модель запрашивает инструменты и есть итерации
            M-->>A: function_call
            A->>T: Проверить аргументы и выполнить обработчик
            T-->>A: Результат или код ошибки
            break Успешная передача оператору
                A->>R: Сохранить статус handed_off
                A-->>U: Подтверждение передачи
            end
            A->>M: function_call_output
        end
        M-->>A: Текст ответа
        A->>R: Сохранить response_id и обновить TTL
        A-->>U: Ответ и статус active
    end
```

Агент делает до пяти итераций обращения к модели. При исчерпании лимита он возвращает сообщение о завершении цикла. Общий таймаут `POST /chat` составляет 45 секунд.

Состояние сессии хранится по паре `customer_id` и `session_id`. Диспетчер сам подставляет эти идентификаторы из контекста запроса в инструменты, которым они нужны. Проверка принадлежности заказа происходит в обработчике заказа. В демонстрационном HTTP API используется фиксированный `customer_id=C001`.

| Инструмент | Источник данных или действие |
| --- | --- |
| `search_products` | Поиск по названию, категории и описанию с учётом наличия и верхней границы цены |
| `get_product_details` | Карточка товара из демо-каталога по `product_id` |
| `get_order_status` | Статус заказа текущего покупателя по `order_id` |
| `search_knowledge_base` | Поиск ближайших фрагментов в PostgreSQL |
| `transfer_to_operator` | Регистрация обращения в памяти процесса и смена статуса сессии в Redis |

## База знаний

```mermaid
flowchart LR
    subgraph Index["Индексация · python -m scripts.index_knowledge"]
        Docs["Markdown + manifest.json"] --> Public["Активные публичные документы"]
        Public --> Chunks["Фрагменты и метаданные"]
        Chunks --> DocVectors["Эмбеддинги фрагментов"]
    end

    subgraph Search["Поиск при ответе агента"]
        Query["search_knowledge_base"] --> QueryVector["Эмбеддинг запроса"]
        QueryVector --> Rank["Косинусное расстояние и фильтр доступа"]
        Rank --> Result["Ближайшие фрагменты → модель"]
    end

    DocVectors --> DB[("knowledge_chunks · pgvector")]
    DB --> Rank
```

[Манифест](../app/data/documents/manifest.json) задаёт источник, версию, статус и уровень доступа документа. Индексация берёт активные публичные документы, делит текст на фрагменты до 300 токенов с перекрытием около 50 и получает векторы через OpenAI Embeddings API. После получения векторов команда полностью пересобирает содержимое `knowledge_chunks` в одной транзакции. При смене `EMBEDDING_MODEL` пересоберите индекс перед поиском.

При запросе репозиторий повторно проверяет `access_level = public` и `is_active = true`, сортирует фрагменты по косинусному расстоянию и возвращает до `limit` результатов. В исходном корпусе есть учебные примеры внутренних и архивных документов.

## Извлечение характеристик

```mermaid
flowchart LR
    Req["POST /extract · описание"] --> Prompt["Промпт с примерами"]
    Prompt --> API["OpenAI Responses API · структурированный ответ"]
    API --> Validate["ProductAttributes · проверка цены и объёма памяти"]
    Validate --> JSON["JSON с характеристиками"]
```

FastAPI проверяет длину описания, а SDK разбирает ответ по схеме `ProductAttributes`. При ошибке модели API возвращает `502`, при невалидном вводе или неположительных значениях цены и объёма памяти — `422`.
