# ADR-002: Версии MCP-протокола и совместимость ревизий

> Уточнение редакции 02: E1 подтвердил modern; legacy остаётся критерием приёмки. Форма fallback — [MCP_API](../MCP_API.md).

- Статус: accepted
- Дата: 2026-12-01
- Роль: Architect

## Контекст

Актуальная ревизия Model Context Protocol на 2026-12-01 — **2026-07-28**
(`modelcontextprotocol.io/specification/latest`, schema.ts в `schema/2026-07-28`). Она принципиально отличается
от предыдущих:

| Аспект | 2025-03-26 … 2025-11-25 (handshake-era) | 2026-07-28 |
|--------|------------------------------------------|------------|
| Инициализация | `initialize` + `notifications/initialized` | `server/discover`, метаданные в каждом запросе (`_meta.io.modelcontextprotocol/protocolVersion`, `clientInfo`, `clientCapabilities`) |
| Сессии | `Mcp-Session-Id` (HTTP), состояние на соединении | Нет протокольных сессий; запросы самодостаточны |
| HTTP GET SSE | Отдельный поток | Удалён; уведомления — через `subscriptions/listen` |
| Server→client requests (sampling, elicitation, roots) | Отдельные JSON-RPC-запросы | **Multi Round-Trip Requests (MRTR)**: `InputRequiredResult` и повтор запроса с `inputResponses` |
| Заголовки HTTP | `MCP-Protocol-Version` (с 2025-06-18) | Дополнительно обязательные `Mcp-Method`, `Mcp-Name`, валидация `HeaderMismatch` (-32020) |
| Возобновление стримов | `Last-Event-ID` | Не поддерживается |

Наблюдения по harness (подробно — `docs/COMPATIBILITY.md`):
- OpenCode: `protocol: auto` по умолчанию проверяет `server/discover` и откатывается на legacy.
- Pi: начинает с `initialize`; `2026-07-28` — только если сервер отверг `initialize` или задано явно.
- Claude Code: v2-runtime (последние версии) спрашивает о новой ревизии; v1 — только legacy.
- Codex, Hermes, DSH — согласование принадлежит их MCP SDK (см. матрицу).

## Решение

1. **Целевые ревизии:** `2026-07-28` (предпочтительная) и `2025-06-18`/`2025-11-25` (legacy-совместимость).
2. Согласование ревизий **не реализуется вручную** — его выполняет MCP Python SDK v2 через FastMCP 4
   (один сервер обслуживает обе «эры» на соединение). Это подтверждено документацией FastMCP 4
   («What's New in FastMCP 4»), а не нашим прототипом — до проверки в harness статус `documented`.
3. Сервер **не хранит состояние в протокольной сессии**. Идентификатор чек-листа передаётся явно
   (в аргументе или через неявный «активный чек-лист» в SQLite, см. ADR-004/ADR-005). Это делает сервер
   совместимым с sessionless-моделью 2026-07-28 и с горизонтальным масштабированием.
4. **Не используем** (в MVP): серверную инициацию sampling/elicitation, `subscriptions/listen`,
   MCP Tasks extension, MCP Apps. Причина: неравномерная поддержка harness (см. матрицу) и отсутствие
   необходимости для ядра.
5. **Skills over MCP (`io.modelcontextprotocol/skills`, SEP-2640 — Final):** п. `proposed` — необязательный
   слой, отдающий ресурс `skill://checklist-llm/SKILL.md`. Ресурсы доступны во всех шести harness, поэтому
   базовая политика доставляется как обычный ресурс (`checklist://policies/agent-policy.md`), а не как расширение.
6. Инструменты объявляют `outputSchema` (structured content) — ревизия 2025-06-18+ поддерживает
   `structuredContent` и `outputSchema`; старые клиенты видят тот же JSON в `content[0].text`.

## Последствия

- Тесты контракта выполняются в двух режимах: handshake-era и 2026-07-28 (определяется возможностью SDK).
- Любое использование session-зависимых возможностей запрещено архитектурным тестом (нет доступа к
  `ctx.session`, состояниям соединения в сервисном слое).
- При переходе harness на 2026-07-28 сервер работает без изменений.

## Источники

- https://modelcontextprotocol.io/specification/latest
- https://modelcontextprotocol.io/specification/2026-07-28/server/tools
- https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http
- https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/stdio
- https://modelcontextprotocol.io/extensions/skills/overview
- https://gofastmcp.com/docs/getting-started/whats-new
