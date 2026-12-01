# ADR-003: FastMCP 4.x как интерфейсный слой, ядро независимо от фреймворка

- Статус: accepted
- Дата: 2026-12-01
- Роль: Architect

## Контекст

Требование: использовать самостоятельный пакет FastMCP (`gofastmcp.com`) и STANDARD MCP,
при этом бизнес-логика не должна зависеть от фреймворка. Мы сравнили варианты:

| Вариант | Плюсы | Минусы |
|---------|-------|--------|
| `mcp` SDK v2 low-level `Server` | Минимум зависимостей | Ручное описание схем, нет structured output «из коробки», больше кода |
| FastMCP 1.0 (встроен в `mcp` SDK v1) | Привычный API | Устаревшая ветка, не поддерживает 2026-07-28 |
| **FastMCP 4.x (standalone)** | Схемы из типизации Pydantic, `outputSchema`/`structuredContent`, `ToolResult`, согласование ревизий, `FastMCPTransport`-клиент для тестов, host-origin guard, `fastmcp install` | Быстрые минорные релизы с ломающими изменениями; требует pin |

## Решение

1. Зависимость **`fastmcp==4.2.6`** (точно), обновление — только через отдельный PR с прогоном тестов контракта.
2. Слои:
   - `domain/` — модели, правила, статусы, рендер Markdown. **Ноль импортов `fastmcp`/`mcp`.**
   - `services/` — сценарии (create/get/next/add/update/complete/finalize/export), работают с репозиторием.
   - `storage/` — SQLite-репозиторий, миграции, транзакции.
   - `adapters/mcp_server.py` — единственный модуль, импортирующий `fastmcp`: декорирует сервисы,
     задаёт `instructions`, `ToolAnnotations`, `outputSchema`, преобразует доменные ошибки в `ToolError`.
   - `adapters/http.py` — сборка Streamable HTTP приложения (bearer-auth, host-origin protection).
3. **Инварианты использования FastMCP:**
   - Инструменты — тонкие: валидация аргументов → вызов сервиса → возврат `dict` (автоматический
     `structuredContent` + `TextContent` с тем же JSON для legacy-клиентов).
   - Возвращаем **`dict`**, а не `str`, чтобы structured content формировался автоматически; богатый
     пользовательский Markdown передаётся отдельным полем `report_markdown`.
   - Ошибки бизнес-логики → `fastmcp.exceptions.ToolError` с машиночитаемым префиксом кода
     (`E_STATE`, `E_DEPENDENCY`, …) и подсказкой восстановления.
   - `mask_error_details=True` — внутренние исключения не утекают клиенту.
   - `dereference_schemas=True` (по умолчанию) — плоские схемы без `$ref`, совместимые с малыми моделями.
4. **Конфигурация сервера:** `FastMCP(name="checklist-llm-mcp", instructions=<политика>, version=<версия>)`.
   `instructions` — короткий (≤ 512 символов в первом абзаце) оркестратор поведения; полная политика — ресурс.
5. Никаких `ctx.sample`, `ctx.elicit`, `UserSession`, `task=True` в MVP.

## Последствия

- Архитектурный тест (`tests/test_architecture.py`) проверяет, что `domain/`, `services/`, `storage/` не импортируют
  `fastmcp`/`mcp`. Это делает ядро переносимым и тестируемым без MCP.
- Обновление FastMCP выполняется обновлением одного pin и прогоном контрактных снапшотов схем.

## Источники

- https://gofastmcp.com/docs/getting-started/welcome
- https://gofastmcp.com/docs/getting-started/installation (версионная политика: pin exact)
- https://gofastmcp.com/docs/servers/tools (structured output, ToolResult, ToolError, masking, timeouts)
- https://gofastmcp.com/docs/servers/server (параметры конструктора)
