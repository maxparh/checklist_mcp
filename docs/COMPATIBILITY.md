# Совместимость harness и версии технологий

- Версия: 1.0 (этап Architect)
- Дата исследования: 2026-12-01
- Связанные: [ARCHITECTURE](ARCHITECTURE.md), [ADR-002](adr/ADR-002-protocol-versions.md),
  [ADR-007](adr/ADR-007-agent-directives.md), [ADR-009](adr/ADR-009-http-security.md),
  [ADR-010](adr/ADR-010-distribution.md)

## 0. Уровни достоверности (обязательно к соблюдению)

| Уровень | Значение |
|---------|----------|
| `documented` | Подтверждено официальной документацией. На нашем сервере **не запускалось**. |
| `prototype-tested` | Подтверждено нашим кодом/экспериментом (FastMCP-клиент, симуляция), но **не в самом harness**. |
| `verified` | Проверено реальным запуском в данном harness на указанном уровне. |

Данные о реальных клиентах — в §9.1; возможности по документации — в §9.2.
Проверки FastMCP-клиентом описаны в §11 и не подтверждают совместимость harness.

---

## 1. Спецификация MCP

- Актуальная ревизия: **`2026-07-28`** (`modelcontextprotocol.io/specification/latest`).
- Существующие схемы: `2024-11-05`, `2025-03-26`, `2025-06-18`, `2025-11-25`, `2026-07-28`, `draft`.
- Ключевые для нас требования:
  - `inputSchema` — валидная JSON Schema (по умолчанию 2020-12); для инструментов без аргументов —
    `{"type":"object","additionalProperties":false}`;
  - `outputSchema` (object) и `structuredContent` — с 2025-06-18; для legacy клиентов следует дублировать JSON
    в `TextContent` (это делает FastMCP автоматически — E1);
  - имена инструментов: 1–128 символов `[A-Za-z0-9_.-]`, уникальны, **детерминированный порядок** `tools/list`;
  - ошибки: протокольные (JSON-RPC) vs tool execution errors (`isError: true`) — вторые предназначены для
    самокоррекции модели;
  - stdio: в stdout **только** корректные MCP-сообщения; логи — в stderr; завершение по EOF stdin;
  - Streamable HTTP (2026-07-28): один POST-endpoint; обязательные заголовки `MCP-Protocol-Version`,
    `Mcp-Method`, `Mcp-Name`; валидация `Origin` (403); рекомендована привязка к `127.0.0.1`; удалён GET-SSE,
    сессии, resumability; server→client запросы — через MRTR (`InputRequiredResult`);
  - Прокол: `list_changed` уведомления — через `subscriptions/listen`.
- Расширения: **Skills over MCP** (SEP-2640, Final) — `skills/list`, `skills/get`, ресурсы `skill://…`;
  требуется поддержка клиента. **Tasks** (`io.modelcontextprotocol/tasks`). **MCP Apps**.
- Вывод для продуктового дизайна: достаточно Tools + Resources + `instructions`; расширения — вне MVP.

Источники: `modelcontextprotocol.io/specification/latest`, `/2026-07-28/server/tools`,
`/2026-07-28/basic/transports/{stdio,streamable-http}`, `/extensions/skills/overview`,
`github.com/modelcontextprotocol/modelcontextprotocol/tree/main/schema`.

## 2. FastMCP (standalone)

| Параметр | Значение | Источник |
|----------|----------|----------|
| Актуальная версия | **4.2.6** (PyPI, `pip index versions fastmcp`) | PyPI |
| `requires_python` | `>=3.11` | PyPI metadata |
| Зависимость MCP SDK | `mcp>=2.3.0,<3.0.0` (через `fastmcp-slim`); E1 на 2.3.0 | PyPI metadata и E1 |
| Ревизии протокола | Согласует handshake и `2026-07-28` на одном сервере | `whats-new` |
| Structured output | Автоматическое `structuredContent` + `content[0].text` для `dict` | `servers/tools`; E1 |
| Схемы | `dereference_schemas=True` по умолчанию (плоские схемы) | `servers/tools`; E1 |
| Ошибки | `ToolError` → `isError:true`; `mask_error_details` не маскирует `ToolError` | `servers/tools`; E1 |
| Транспорты | stdio (по умолчанию), HTTP (Streamable), SSE (устаревший) | `deployment/running-server` |
| HTTP-защита | `host_origin_protection`, `allowed_hosts`, `allowed_origins`, `stateless_http` | `deployment/http`; E4 |
| Аутентификация | `StaticTokenVerifier` (статический bearer), OAuth-провайдеры | `deployment/http`; E4 |
| Тестирование | `Client(transport=mcp)`, `PythonStdioTransport`, `pytest-asyncio` `asyncio_mode=auto` | `servers/testing`; E1 |
| Распространение | `fastmcp install {claude-code, claude-desktop, cursor, gemini-cli, goose, mcp-json, stdio}` | `cli/install-mcp` |
| Версионная политика | ломающие изменения возможны в минорных версиях → **pin exact** | `getting-started/installation` |
| Python 3.14 | Wheels устанавливаются (E1, Python 3.14.10) | E1 |

Специфика FastMCP 4, влияющая на дизайн:
- удалены `ctx.sample()`, `ctx.sample_step()`, `ctx.list_roots()`; `ctx.elicit()` только в handshake-era;
  современный путь — `InputRequiredResult` (не используем);
- `UserSession` требует аутентификации (не используем — состояние в SQLite);
- Tasks extension требует `fastmcp-tasks` (не используем);
- `Client("server.py")` устаревает — передавать `Path` для локальных скриптов.

## 3. OpenAI Codex

| Свойство | Значение | Уровень |
|----------|----------|---------|
| Конфиг | `~/.codex/config.toml` (или `.codex/config.toml` в trusted-проекте) | documented |
| Transports | stdio и Streamable HTTP | documented |
| stdio-поля | `command` (обяз.), `args`, `env`, `env_vars`, `cwd` | documented |
| HTTP-поля | `url`, `auth` (`oauth`/`chatgpt`), `bearer_token_env_var`, `http_headers`, `http_headers_helper`, `scopes` | documented |
| `instructions` | Читает и использует как server-wide guidance; рекомендует первые 512 символов самодостаточными | documented |
| Resources | В текущей странице MCP-документации Codex **не описаны** (только Tools и instructions) → сервер не должен зависеть от чтения ресурсов | documented (отсутствие) |
| Протокол | Не указан; реализуется SDK-клиентом Codex | documented (не детализирован) |
| Подтверждения | `default_tools_approval_mode` (`auto`/`prompt`/`writes`/`approve`), учитывает read-only | documented |
| Лимиты | `tool_timeout_sec` (по умолч. 60), `startup_timeout_sec` (10), `output_token_limit` | documented |
| `fastmcp install` | **Нет** клиента codex → используем `config.toml`-сниппет | documented |

Риск: если Codex не показывает ресурсы, политика должна быть целиком в `instructions` (ADR-007).

## 4. OpenCode

| Свойство | Значение | Уровень |
|----------|----------|---------|
| Конфиг | `opencode.jsonc` (`mcp.servers.<name>`), CLI `opencode mcp add` | documented |
| stdio | `type:"local"`, `command:[…]`, `environment`, `cwd`, `disabled` | documented |
| HTTP | `type:"remote"`, `url`, `headers`, `oauth`, `protocol` (`auto`/`legacy`/`2026-07-28`), `pool` | documented |
| Инструменты | Имена `<server>_<tool>`; по умолчанию **Code Mode** (инструменты вызываются из скрипта); `codemode:false` — прямой доступ | documented |
| `instructions` | Добавляются в системный промпт внутри `<mcp_instructions>` | documented |
| Resources | Через встроенные `list_mcp_resources`/`read_mcp_resource` (подчиняются permissions) | documented |
| Prompts | MCP-промпты → команды `/server:prompt` | documented |
| Sampling/elicitation | Elicitation — формы; sampling не упомянут для клиента | documented |
| Notifications | `notifications/tools/list_changed` в нашем сервере не используются | documented |
| Timeouts | startup 30 s, catalog 30 s, execution 12 h | documented |
| Context | `_meta["ai.opencode/sessionID"]` | documented |

Проверено независимо (external review, 2026-12-01): провайдеры OpenCode не поддерживают `notifications/message`
и sampling — наши инструменты не полагаются ни на что из этого; вызовы идут как обычные tool-вызовы (в Code Mode —
через скрипт); elicitation не используется.

Важно: Code Mode означает, что схемы инструментов видны модели в **скриптовом** контексте; компактность схем и
стабильность имён критичны (ADR-005).

## 5. Claude Code

| Свойство | Значение | Уровень |
|----------|----------|---------|
| Способы | `claude mcp add` (stdio/http/sse/ws), `.mcp.json`, `~/.claude.json`, `add-json` | documented |
| stdio | `command`, `args`, `env`; `CLAUDE_PROJECT_DIR` в окружении; остановка: SIGINT→SIGTERM→SIGKILL (POSIX), закрытие stdin (Windows) | documented |
| HTTP | `--transport http`, `--header`, `type:"http"` (алиас `streamable-http`), автопереключение на SSE | documented |
| `instructions` | Страница MCP не описывает использование `instructions` → не гарантировано | documented (отсутствие) |
| Resources | `@`-упоминания `@server:resource`, `ListMcpResourcesTool`/`ReadMcpResourceTool` (раздел resources) | documented (см. ниже) |
| Prompts | Слэш-команды `/mcp__server__prompt` | documented |
| Elicitation | Диалог подтверждения; hooks `Elicitation` | documented |
| Протокол | v1-runtime (SDK 1.x, до 2025-11-25), v2-runtime (SDK 2.0, 2026-07-28); выбор — `MCP_SDK_GENERATION`, `MCP_PROTOCOL_NEGOTIATION` | documented |
| `list_changed` | Обрабатывается, на v2 — через удержание стрима | documented |
| Таймауты | `MCP_TIMEOUT`, `MCP_TOOL_TIMEOUT` (≈28 h по умолчанию), idle timeout 30 min для stdio | documented |
| `fastmcp install claude-code` | **Есть** | documented |
| Skills/расширения | Через плагины Claude Code (вне MCP) | documented (не для нас) |

Уточнение по Resources: в загруженном фрагменте страницы `code.claude.com/docs/en/mcp` раздел resources не
встретился полностью; наличие `ListMcpResourcesTool` задокументировано на странице инструментов Claude Code.
Для Planner/Developer: перед релизом Reviewer проверяет на реальном Claude Code (статус `verified`).

## 6. DeepSeek Harness (DSH)

| Свойство | Значение | Уровень |
|----------|----------|---------|
| Конфиг | `cordis.patch.yml` профиля (`$DSH_HOME/profiles/<p>/…`): запись `@deepseek-ai/dsh-mcp-client` | documented |
| stdio | `serverName`, `transport: stdio`, `command`, `args`, `env`, `cwd`; env «scrub» секретов | documented |
| HTTP | `transport: streamable-http`, `url`, `headers`, `oauth` | documented |
| Имена инструментов | `mcp__<serverName>__<tool>` (стабильная функция имени) | documented |
| `toolLoading` | `eager` (по умолчанию) или `on-demand` (`mcp__<s>__load_tools`) | documented |
| `instructions` | Литеральные, лимит `maxInstructionBytes` (32 768) | documented |
| Resources | Общие инструменты ресурсов в профилях; чтение по требованию | documented |
| НЕ поддерживается | MCP prompts, elicitation, tasks extension, resource subscriptions | documented |
| Протокол | SDK-согласование (2026-07-28 с откатом); stdio — пробный процесс перед рабочим | documented |
| Таймауты | `toolCallTimeoutMs` 60 000; `startupTimeoutMs` opt-in; reconnect 10 попыток | documented |
| MCP prompts / elicitation / tasks / subscriptions | **Не поддерживаются** (документированный раздел «Limits») | documented |

## 7. Hermes Agent

| Свойство | Значение | Уровень |
|----------|----------|---------|
| Конфиг | `~/.hermes/config.yaml` → `mcp_servers.<name>` | documented |
| stdio | `command`, `args`, `env`, `cwd`, `lazy`, `idle_timeout_seconds`, `single_instance` | documented |
| HTTP | `url`, `headers`, `auth: oauth`, mTLS, `identity_header` | documented |
| Имена инструментов | `mcp_<server>_<tool>` | documented |
| `instructions` | Не описаны явно; политика должна быть в описаниях инструментов | documented (отсутствие) |
| Resources/Prompts | Через утилиты `list_resources`/`read_resource`/`list_prompts`/`get_prompt`, если сессия поддерживает | documented |
| Sampling | Включён по умолчанию (сервер может запрашивать LLM) — мы не используем | documented |
| Фильтры | `tools.include/exclude` (glob), `prompts/resources` флаги | documented |
| Параллелизм | По умолчанию последовательно (`supports_parallel_tool_calls: false`) | documented |
| Каталог | Nous-curated `optional-mcps/`; свой сервер — через ручной `mcp_servers` | documented |

## 8. Pi Coding Agent

| Свойство | Значение | Уровень |
|----------|----------|---------|
| Конфиг | `~/.pi/agent/mcp.json` и `.pi/mcp.json`; `pi mcp add` | documented |
| stdio | `command`, `args`, `env`, `cwd` | documented |
| HTTP | `url`, `headers`, `oauth`; SSE **не поддерживается** | documented |
| Имена инструментов | `mcp__<server>__<tool>` | documented |
| Exposure | `codemode` (по умолчанию, недоступен напрямую), `deferred`, `direct`, `hidden`; `toolExposure` по паттернам | documented |
| Протокол | начинает с `initialize`; `2026-07-28` — при заданном `protocol` или отказе сервера | documented |
| Resources | `list_mcp_resources`, `read_mcp_resource` (как Codex/OpenCode) | documented |
| Elicitation/Sampling | Не поддерживаются (вызовы, требующие ввода, завершаются ошибкой) | documented |
| Инструкции | Описание сервера (`description`) / server instructions в `mcp_servers`-секции промпта | documented |
| Усечение результатов | > 20 КБ — усечение середины + файл | documented |

Вывод: для Pi необходимо поставить `exposure:"direct"` (или `toolExposure`) в рекомендованной конфигурации,
иначе модель не увидит инструменты без codemode-скрипта.

## 9. Матрица совместимости

### 9.1. Экспериментальный stdio MVP: реальные клиенты

| Клиент и режим | Сервер | Каталог инструментов | Успешный вызов | Вызов реальной LLM | Полный цикл LLM | Передача незаконченной работы |
|---|---|---|---|---|---|---|
| OpenCode CLI 2.4.3, общий сервис | `verified`: connected | Видимость `checklist_llm` через Code Mode; весь каталог отдельно не снят | `verified`: `resume` | `verified`: Ollama qwen3:1.7b по явной инструкции; выбор по общей цели не проверен | Не проверен | Не проверена |
| OpenCode CLI 2.4.3, `--standalone` | Сервер не обнаружен; причина открыта | — | — | — | — | — |
| OpenCode Desktop | `documented`, отдельно не запускался | — | — | — | — | — |
| Codex app-server 0.171.0-alpha.13.2 | `verified` | `verified`: 8 | `verified`: прямой RPC `resume` | Не проверен | Не проверен | Не проверена |
| Claude Code, DSH, Hermes, Pi | `documented` | — | — | — | — | — |

OpenCode и Codex прочитали один закрытый ID на ревизии 8. Полный технический цикл
и продолжение `in_progress` независимым stdio-процессом воспроизведены скриптовым
клиентом. Доказательства: [ревью](../.handoff/reports/03-reviewer.md);
[план LLM-испытаний](review/LLM_ACCEPTANCE_TEST_PLAN.md).

### 9.2. Возможности клиентов по документации

**Легенда:** ✔ — поддерживается и доступно агенту; ◐ — частично/через обходной путь; ✘ — не поддерживается;
? — не подтверждено документацией (требует проверки). В скобках — уровень: d=documented, p=prototype-tested.

| Возможность | Codex | OpenCode | Claude Code | DeepSeek Harness | Hermes | Pi |
|-------------|-------|----------|-------------|------------------|--------|----|
| stdio | ✔ d | ✔ d | ✔ d | ✔ d | ✔ d | ✔ d |
| Streamable HTTP | ✔ d | ✔ d (`protocol:auto`) | ✔ d (v2 runtime) | ✔ d | ✔ d | ✔ d |
| HTTP OAuth клиента | ✔ d | ✔ d | ✔ d | ✔ d | ✔ d | ✔ d |
| HTTP статический Bearer | ✔ d | ✔ d (`headers`) | ✔ d (`--header`) | ✔ d (`headers`) | ✔ d (`headers`) | ✔ d (`headers`) |
| Протокол 2026-07-28 | ? | ✔ auto-проверка d | ✔ v2 d (по умолчанию v2 на новых версиях) | ✔ SDK d | ? (SDK MCP Python) | ◐ (по `protocol`) d |
| Legacy handshake | ✔ (по умолчанию SDK) d | ✔ d | ✔ v1 d | ✔ d | ✔ d | ✔ d (по умолчанию) |
| `instructions` | ✔ d | ✔ d | ? | ✔ d | ? | ◐ (описание/инструкции) d |
| Resources | ? | ✔ d | ✔ d¹ | ✔ d | ✔ d | ✔ d |
| Prompts | ✘ d | ✔ d | ✔ d | ✘ d | ✔ d | ✘ d |
| Sampling (сервер→LLM) | ? | ? | ? | ✘ use не документирован | ✔ d | ✘ d (errors) |
| Elicitation | ? | ✔ d | ✔ d | ✘ d | ✔ d (по умолчанию) | ✘ d |
| Tasks extension | ? | ? | ✔ (MCP tasks, v2.1.304+) d | ✘ d | ? | ? |
| Skills over MCP (SEP-2640) | ? | ? | ? | ? | ? | ? |
| `outputSchema`/`structuredContent` | ? | ? | ? | ? | ? | ? (клиент принимает content) |
| read-only hints | ✔ d (`approval_mode`) | ✔ d (permissions) | ✔ d (подтверждения) | ✔ d | ✔ d (`readOnlyHint` unprompted) | ✔ d (`pi.getAllTools`) |
| `list_changed` | ? | ? | ✔ d | ✔ d | ✔ d | ✔ d |
| Таймаут инструмента (по умолч.) | 60 s d | 12 h d | ~28 h d | 60 s d | ? | 60 s d |
| Усечение больших результатов | `output_token_limit` d | ? | есть лимиты d | image/token контекст | ? | 20 КБ d |

¹ Claude Code: наличие `ListMcpResourcesTool` подтверждено на странице инструментов; поведение в `--output-format
stream-json` не проверялось.

**Продуктовые следствия:**
1. Полагаться можно только на **Tools** (+ `instructions`, где есть). Resources — вспомогательный канал.
2. Никаких sampling/elicitation/tasks в MVP — их нет в DSH и Pi.
3. Для Pi и OpenCode рекомендовать конфигурацию с прямым доступом к инструментам (`exposure:"direct"`,
   `codemode:false`) — иначе меньше объяснимость.
4. Компактность имён/схем важна: DSH/Pi/OpenCode/Hermes переименовывают инструменты с префиксами
   (`mcp__srv__tool`), удлиняя их; имена инструментов должны быть короткими (`≤ 20` символов, чтобы `mcp__`
   + префикс + имя не превышали 48).

## 10. Бюджеты и лимиты (для конфигураций и документации)

| Параметр | Значение | Кто задаёт |
|----------|----------|------------|
| `tool_timeout` | начальная рекомендация 120 s; уточнить после E2E | конфиг harness |
| `startup_timeout` | стандартный (10–30 s) | конфиг harness |
| Размер ответа | `next` ≤4 KiB, inline содержимое `export` ≤256 KiB; выше — CLI | сервер |
| Имя инструмента | `checklist_complete` (18 символов) — максимум | сервер |

## 11. Что проверено нашим кодом (prototype-tested)

| Гипотеза | Результат | Где |
|----------|-----------|-----|
| `structuredContent` + дубль JSON в `content` | ✔ | E1 |
| `ToolError` → `isError:true` | ✔ | E1 |
| Плоские схемы без `$ref`, Literal → enum | ✔ | E1 |
| `instructions` доходят без искажений | ✔ | E1 |
| Ресурсы и шаблоны читаются | ✔ | E1 |
| stdio через субпроцесс (как harness) | ✔ | E1 |
| Протокол 2026-07-28 в FastMCP-клиенте (in-memory и stdio) | ✔ | E1 |
| HTTP 401/403/Origin guard | ✔ | E4 |
| SQLite конкурентность (16 потоков, 8 процессов) | ✔ | E2 |
| Windows `os.replace` при открытом файле | PermissionError; запись in-place не является атомарным fallback | E2 |
| Исходная схема slug/ACTIVE | Прототип показывал коллизии; заменена UUID и SQL-указателем | E5 / ADR-011 |

Все — на FastMCP и синтетических клиентах; `prototype-tested` относится к отдельным
примитивам, а совместимость реальных harness остаётся `documented`. Полные трассы
E1–E5 и Mermaid локальные и игнорируются Git; [независимое ревью](review/ARCHITECTURE_REVIEW.md)
сохраняет краткую процедуру, версии и результаты. Редакция 02 отдельно хранит
[воспроизводимый результат DDL](review/BATCH_DDL_RESULT.md).

Для разработки: `data_dir` и `project_id` должны совпадать у продолжающих работу
harness. Один shape, JSON text fallback для legacy; точную выдачу полей и согласование
legacy измерить на pin. Настоящий OpenCode → Codex проверяется отдельно от двух stdio
процессов. Запуск из локального wheel на Windows/Linux, без предположения о публикации.

## 12. Источники (на 2026-12-01)

1. MCP: https://modelcontextprotocol.io/specification/latest ; https://modelcontextprotocol.io/specification/2026-07-28/server/tools ;
   …/basic/transports/stdio ; …/basic/transports/streamable-http ; https://modelcontextprotocol.io/extensions/skills/overview ;
   https://github.com/modelcontextprotocol/modelcontextprotocol/tree/main/schema
2. FastMCP: https://gofastmcp.com/docs/getting-started/{welcome,installation,whats-new} ; /servers/{server,tools,resources,testing} ;
   /deployment/{running-server,http} ; /cli/install-mcp
3. Codex: https://developers.openai.com/codex/mcp
4. OpenCode: https://opencode.ai/docs/mcp-servers
5. Claude Code: https://code.claude.com/docs/en/mcp (раздел Resources — страница инструментов Claude Code)
6. DeepSeek Harness: https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/subsystems/mcp.md ;
   …/packages/mcp/mcp-client/README.md
7. Hermes: https://github.com/NousResearch/hermes-agent/blob/main/website/docs/user-guide/features/mcp.md
   (сайт `hermes-agent.nousresearch.com/docs/...` отдал HTTP 403 при машинной загрузке)
8. Pi: https://docs.pi.dev/latest/mcp
9. PyPI JSON API: `fastmcp`, `mcp`, `pydantic`, `pydantic-settings`, `pytest`, `pytest-asyncio`, `ruff`, `mypy`, `uvicorn`.

## Повтор Developer: финальная стабилизация

- **Codex app-server 0.171.0-alpha.13.2 — PASSED, прямой RPC.** В Windows
  CLI поставляется как `app/resources/codex.exe` внутри пакета `OpenAI.Codex`;
  в `PATH` его не было. Изолированный `CODEX_HOME`, установленный wheel:
  обнаружены ровно восемь инструментов, `resume` и `get` вернули ожидаемые
  ID и ревизию существующего чек-листа. Model turn не выполнялся.
- **OpenCode CLI 2.4.3 — PASSED для подключения:** `opencode mcp list` показал
  `checklist connected`. Повтор с `ollama/qwen3:1.7b` по точной подсказке
  не вызвал целевой MCP tool. Это результат модельной пробы, а не отказ
  сервера. Прежняя успешная модельная проба остаётся исторической.
- **OpenCode Desktop, самостоятельный выбор tool и полный агентный цикл —
  NOT_TESTED** на этом этапе. Прямой вызов и каталог в Codex сами по себе
  не подтверждают передачу работы между реальными агентами.
## Независимая матрица MVP 01 (`974cd7c`)

Уровни: L0 — конфигурация, L1 — сервер, L2 — каталог, L3 — RPC, L4 — явный вызов моделью, L5 — самостоятельный выбор, L6 — полный цикл, L7 — незавершённая передача. Данные прежних итераций ниже исторические.

| Harness / режим | Наивысший уровень данного ревью | Результат / ограничение |
|---|---|---|
| OpenCode CLI 2.4.3 shared | L1 | `checklist connected`; явный модельный повтор не вызвал Checklist MCP. |
| OpenCode CLI standalone | — | `No MCP servers configured`; причина не установлена. |
| OpenCode Desktop | — | Ручное испытание в правильном Location. |
| Codex app-server 0.171.0-alpha.13.2 | L3 | Восемь инструментов, прямые resume/get; без модельного turn. |
| Codex CLI / Desktop | L0 | Бинарник CLI обнаружен в Desktop; модельный запуск и GUI не проверены. |
| Claude Code, DeepSeek Harness, Hermes Agent, Pi | L0 | Сверка на уровне стандартного stdio и описаний; доступные CLI не обнаружены. |

[Трасса диагностики](testing/evidence/acceptance-01/harness.txt).
