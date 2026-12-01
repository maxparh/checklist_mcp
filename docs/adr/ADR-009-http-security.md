# ADR-009: Безопасность stdio и Streamable HTTP

> Редакция 02: область проекта, пути, лимиты, Host/Origin и обработка данных ниже заменены [ADR-011](ADR-011-architecture-review-revision.md), п. 7, и [MCP_API](../MCP_API.md).

- Статус: accepted
- Дата: 2026-12-01
- Роль: Architect

## Контекст

Сервер работает локально (stdio) и может быть поднят удалённо (Streamable HTTP). Требования спецификации:
валидация входа/выхода, контроль доступа для HTTP, валидация `Origin` (защита от DNS-rebinding), привязка к
localhost при локальной работе.

Инструменты работают с файловой системой только в пользовательском каталоге данных (БД, отчёты), но
пользовательские строки (пути артефактов, `project_key`, `checklist_id`) проходят через сервер.

## Решение

### stdio
1. Сервер пишет **только** JSON-RPC в stdout; логи — в stderr (`logging` на `sys.stderr`). Любая отладочная
   печать в stdout запрещена (нарушает протокол — спецификация stdio: «MUST NOT write anything to stdout that is
   not a valid MCP message»).
2. Начальное окружение читается только для настройки: `CHECKLIST_LLM_MCP_DATA_DIR`,
   `CHECKLIST_LLM_MCP_PROJECT`, `CHECKLIST_LLM_MCP_LOG_LEVEL`. Секретов сервер не требует и не хранит.
3. Корректное завершение: закрытие stdin (EOF) → graceful exit ≤ 2 с; SIGTERM/`TerminateProcess`
   (Windows) — без изменения состояния, так как все транзакции синхронные.

### Streamable HTTP (MVP)
1. По умолчанию привязка к `127.0.0.1`; `--host 0.0.0.0` требует явного флага и токена.
2. **Bearer-токен обязателен** для HTTP: `CHECKLIST_LLM_MCP_HTTP_TOKEN` (минимум 24 символа, иначе сервер
   отказывается стартовать). Используется `StaticTokenVerifier` (E4 подтвердил: без токена → `401`,
   `WWW-Authenticate: Bearer`).
3. **Origin/Host guard** — `host_origin_protection=True` с явными `allowed_hosts` и `allowed_origins`
   (E4 подтвердил: чужой `Origin` → `403`, причём проверка срабатывает ДО авторизации).
4. **Stateless-режим** (`stateless_http=True`) — рекомендуемый для масштабирования; состояние — в SQLite.
5. `/health` — неаутентифицированный `GET` (намеренно, для probes), возвращает только `{"status":"ok"}`.
6. TLS — на стороне обратного прокси (документируется), сам сервер TLS не терминирует.

### Валидация данных
1. Все входные аргументы валидируются Pydantic через схемы инструментов; `checklist_id` — регулярка `^cl_[a-z0-9]{8,}$`
   (в принимаемых вариантах `cl_<hex>`).
2. `project_key` — slugify с защитой от `..`, `\`, абсолютных путей и Windows-резервированных имён
   (`CON`, `NUL`, …) (E5); результирующий каталог проверяется на принадлежность `data_dir` (`resolve` +
   `is_relative_to`).
3. Пути в `evidence` не открываются сервером; сервер лишь форматирует их в отчёте (без shell-инъекций:
   никаких `eval`/`subprocess`).
4. Длина строк ограничена (`goal` ≤ 4 000, `method`/`result` ≤ 8 000, `evidence` ≤ 50 элементов,
   элемент ≤ 2 000); общий размер ответа ограничен (NFR-04).
5. При распространении через HTTP — лимит числа чек-листов и задач (настраиваемый, по умолчанию 200 чек-листов,
   2 000 задач на чек-лист) → `E_LIMIT`.

## Последствия

- Тесты безопасности: `tests/security/test_http_guard.py` (401/403), `test_paths.py` (E5-кейсы),
  `test_stdio_purity.py` (stdout содержит только JSON-RPC).
- Никаких секретов в логах; ошибки инструментов не содержат содержимого файлов.

## Источники

- https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http (Origin, localhost,
  authentication)
- https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/stdio (stdout purity)
- https://modelcontextprotocol.io/specification/2026-07-28/server/tools (security considerations)
- https://gofastmcp.com/docs/deployment/http (host_origin_protection, StaticTokenVerifier, custom routes)
- E4/E5 результаты
