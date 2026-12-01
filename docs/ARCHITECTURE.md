# Архитектура Checklist LLM MCP

- Версия: 1.0 (этап Architect)
- Дата: 2026-12-01
- Связанные документы: [PROJECT](PROJECT.md) · [MCP_API](MCP_API.md) · [DATA_MODEL](DATA_MODEL.md) ·
  [COMPATIBILITY](COMPATIBILITY.md) · [IMPLEMENTATION_PLAN](IMPLEMENTATION_PLAN.md) · [TEST_STRATEGY](TEST_STRATEGY.md) · [ADR](adr/README.md)

---

## 1. Обзор

Checklist LLM MCP — это MCP-сервер, который ведёт **персистентный чек-лист работы агента**. Сервер выступает
«системой записи» (source of truth) о плане, выполнении и доказательствах, а агент — исполнителем.

Архитектурный тезис: **сервер не управляет циклом генерации**, поэтому контроль делится на три уровня:

| Уровень | Механизм | Гарантия |
|---------|----------|----------|
| **Сервер** (обязательный) | Гейт `finalize`, валидация переходов, доказательства, зависимости, ревизии, история | Гарантия корректности состояния независимо от модели |
| **Инструкции агента** (переносимый) | `instructions` сервера + ресурс-политика + `next_hint` в ответах | Агент знает порядок вызовов |
| **Harness** (опциональный) | hooks/команды/скиллы/AGENTS.md, `allowed-tools`, подтверждения | Дополнительные эвристики (не гарантия) |

## 2. Принципы

1. Ядро (домен/сервисы/хранилище) **не импортирует** `fastmcp`/`mcp` (ADR-003).
2. Единственный источник достоверного состояния — SQLite (ADR-004); Markdown/JSON — проекции.
3. Контракт инструментов — 8 инструментов с плоскими схемами (ADR-005).
4. Состояние самодостаточно: любой harness/процесс может продолжить через `resume` (ADR-002).
5. Ошибки — машиночитаемые (`E_*`) и исправимые моделью.
6. Минимум зависимостей: stdlib + FastMCP + Pydantic.

## 3. Контекстная диаграмма (C4, уровень 1)

```mermaid
flowchart LR
    User([Пользователь]) -->|"задача на естественном языке"| Host

    subgraph Hosts["LLM Harness (любой из шести)"]
        Host["Codex · OpenCode · Claude Code<br/>DeepSeek Harness · Hermes · Pi"]
        Model["LLM (в т.ч. локальная 4–12B)"]
        Host <--> Model
    end

    Host <-->|"MCP stdio (основной)<br/>или Streamable HTTP"| Server

    subgraph Server["Checklist LLM MCP"]
        Adapter["FastMCP адаптер<br/>(tools, resources, instructions)"]
        Core["Ядро: domain + services"]
        Store[("SQLite<br/>checklist.sqlite3")]
        Proj["Проекции<br/>report.md, state.json"]
        Adapter --> Core --> Store
        Core --> Proj
    end

    User -->|"читает отчёт"| Proj
```

Внешних сервисов нет: сервер не делает сетевых вызовов (NFR-09), не требует LLM и API-ключей.

## 4. Диаграмма компонентов (C4, уровень 2)

```mermaid
flowchart TB
    subgraph Adapters["adapters/ — слой MCP (единственный, импортирующий fastmcp)"]
        MCP["mcp_server.py<br/>8 tools + 2 resources<br/>instructions, ToolAnnotations,<br/>ToolError-маппинг"]
        HTTP["http.py<br/>Streamable HTTP app<br/>StaticTokenVerifier,<br/>host_origin_protection, /health"]
        CLI["cli.py<br/>serve | doctor | config | export/import"]
    end

    subgraph Services["services/ — сценарии (чистый Python)"]
        CS["ChecklistService<br/>init/resume/replan/import/reset"]
        NS["NextPlanner<br/>волна, тупики"]
        TS["TaskService<br/>add/update/complete"]
        FS["FinalizeGate<br/>проверки + отчёт"]
        ES["ExportService<br/>json/markdown/jsonl"]
    end

    subgraph Domain["domain/ — модели и правила (чистый Python)"]
        Models["models.py<br/>Checklist, Task, Event, Status"]
        Rules["rules.py<br/>переходы, зависимости,<br/>доказательства, waiver"]
        Report["report.py<br/>Markdown рендер (чистая функция)"]
        Errors["errors.py<br/>DomainError(E_*)"]
        Policy["policy.py<br/>instructions + agent-policy текст"]
    end

    subgraph Storage["storage/ — персистентность"]
        Repo["repository.py<br/>SQLiteRepository,<br/>BEGIN IMMEDIATE, ревизии"]
        Migr["migrations.py<br/>schema v1…"]
        Proj["projection_writer.py<br/>атомарная запись + Windows fallback"]
        Paths["paths.py<br/>data_dir, project_key,<br/>slugify, защита путей"]
    end

    MCP --> Services
    HTTP --> MCP
    CLI --> Services
    CLI --> HTTP
    Services --> Domain
    Services --> Repo
    Repo --> Migr
    Repo --> Paths
    Services --> Proj
    Proj --> Paths
```

Зависимости направлены внутрь: `adapters → services → domain`; `services → storage`; `domain` не зависит ни от
чего, кроме stdlib/Pydantic.

## 5. Структура Python-пакета

```
checklist-llm-mcp/
├── pyproject.toml
├── uv.lock
├── fastmcp.json
├── LICENSE  README.md  CHANGELOG.md
├── src/checklist_llm_mcp/
│   ├── __init__.py            # __version__, публичный API (без импорта fastmcp)
│   ├── __main__.py            # entry point: изолирует импорт adapters.cli
│   ├── domain/
│   │   ├── __init__.py
│   │   ├── models.py          # Pydantic-модели: Checklist, Task, Event, Snapshot, Wave
│   │   ├── enums.py           # TaskStatus, TaskPriority, ChecklistStatus, CompletionMode
│   │   ├── rules.py           # матрица переходов, проверки зависимостей/доказательств/waiver
│   │   ├── planner.py         # NextPlanner: выбор волны, блокеры
│   │   ├── report.py          # render_report(snapshot) -> Markdown
│   │   ├── policy.py          # SERVER_INSTRUCTIONS + AGENT_POLICY (Markdown)
│   │   └── errors.py          # DomainError + коды E_*
│   ├── storage/
│   │   ├── __init__.py
│   │   ├── paths.py           # data dir, project dir, slugify, atomic write
│   │   ├── db.py              # connection factory, PRAGMA, pool, lock, retry
│   │   ├── migrations.py      # SCHEMA_VERSION, migrate(conn)
│   │   ├── repository.py      # SqliteRepository (CRUD + events + revision)
│   │   └── projection.py      # write_report/write_state (атомарно)
│   ├── services/
│   │   ├── __init__.py
│   │   ├── checklist_service.py
│   │   ├── task_service.py
│   │   ├── finalize_service.py
│   │   └── export_service.py
│   ├── adapters/
│   │   ├── __init__.py
│   │   ├── mcp_server.py      # build_server(config) -> FastMCP
│   │   ├── tool_models.py     # входы/выходы инструментов (плоские)
│   │   ├── errors.py          # DomainError -> ToolError, error payload
│   │   ├── http.py            # create_http_app(...)
│   │   └── cli.py             # argparse: serve/doctor/config/export/import
│   └── config.py              # Settings (pydantic-settings), env-переменные
├── tests/                     # см. TEST_STRATEGY.md
├── examples/harness/          # конфиги шести harness
├── scripts/check_architecture.py
└── .github/workflows/ci.yml
```

Правила именования: модули — snake_case; публичные функции сервисов — глаголы (`init_checklist`,
`advance_next`, `complete_task`, `finalize`); коды ошибок — `E_<UPPER_SNAKE>`.

## 6. Жизненные циклы

### 6.1 Жизненный цикл чек-листа

Состояния: `draft` (создан, план не подтверждён), `active`, `completed`, `failed` (финализация признана
провалом по решению пользователя), `abandoned` (сессия закрыта без финализации — вычисляется как активный без
активности N дней, или явно через `reset`). В MVP хранится `active | completed` + флаг `closed_reason`.

```mermaid
stateDiagram-v2
    [*] --> draft: checklist_llm(init)<br/>plan согласован
    draft --> active: первая волна выдана<br/>(checklist_next) или add/update
    active --> active: add / update / complete / replan
    active --> completed: finalize<br/>[все required completed<br/>или waived]
    active --> active: finalize отклонён (E_FINALIZE)<br/>остаётся active
    active --> abandoned: reset / export+reset
    completed --> [*]
    abandoned --> [*]
    note right of completed
        Отчёт заморожен; правки запрещены,
        кроме export
    end note
```

Правила:
- `draft → active` происходит автоматически при первом `next`/`add`/`update` (агент начал работу) или сразу,
  если `checklist_llm(action="init", start=true)`.
- `completed` необратим (immutable снимок); повторный `finalize` идемпотентен.
- `finalize` на `draft`/`active` с незакрытыми требованиями → `E_FINALIZE`; состояние не меняется.

### 6.2 Жизненный цикл задачи

```mermaid
stateDiagram-v2
    [*] --> pending: checklist_llm(init)/checklist_add
    pending --> in_progress: checklist_update<br/>(status=in_progress, method)
    pending --> skipped: checklist_complete<br/>(status=skipped, waiver*)
    in_progress --> completed: checklist_complete<br/>[method + evidence; deps closed]
    in_progress --> failed: checklist_complete<br/>[method + result; deps closed]
    in_progress --> blocked: checklist_complete<br/>[blocked_reason]
    in_progress --> pending: checklist_update<br/>(status=pending — отмена старта)
    blocked --> in_progress: checklist_update<br/>[blocked_reason снят]
    blocked --> failed: checklist_complete<br/>[result]
    failed --> in_progress: checklist_update<br/>[re-open; новые доказательства]
    failed --> skipped: checklist_complete<br/>[waiver*]
    skipped --> pending: checklist_update<br/>[unskip]
    completed --> pending: checklist_update<br/>[reopen, только если чек-лист active]
    completed --> [*]
    note right of skipped
        *required + skipped требует waiver;
        иначе E_FINALIZE при finalize
    end note
```

Полная матрица переходов и права полей — `DATA_MODEL.md` §4.2.

### 6.3 Последовательность типичного рабочего цикла

```mermaid
sequenceDiagram
    autonumber
    actor U as Пользователь
    participant A as Агент (LLM)
    participant S as Checklist LLM MCP
    participant DB as SQLite

    U->>A: «Сделай … по чек-листу»
    A->>S: checklist_llm(action="init", goal, plan=[…])
    S->>DB: BEGIN IMMEDIATE<br/>insert checklist<br/>insert tasks<br/>append event<br/>COMMIT
    S-->>A: {checklist_id, revision, wave, next_hint}

    loop пока есть волны
        A->>S: checklist_next(checklist_id)
        S->>DB: read data<br/>planner.wave()
        S-->>A: {wave, counts, blocked, next_hint}
        A->>A: выполняет задачи (инструменты harness)
        A->>S: checklist_update(task_id, status="in_progress", method="…")
        A->>S: checklist_complete(task_id, status="completed", method, result, evidence)
        S->>DB: BEGIN IMMEDIATE<br/>rules.check()<br/>update task<br/>append event<br/>COMMIT
        S-->>A: compact snapshot
    end

    A->>S: checklist_finalize(checklist_id)
    alt все обязательные закрыты
        S->>DB: close checklist<br/>write report.md<br/>write state.json
        S-->>A: {status:"completed", report_markdown}
        A->>U: Markdown-отчёт + сообщение
    else есть незакрытые
        S-->>A: isError E_FINALIZE {blocking:[…]}
        A->>A: продолжает работу / сообщает о блокировке
    end
```

### 6.4 Взаимодействие процессов (несколько harness)

```mermaid
flowchart LR
    subgraph P1["Codex session (stdio process)"]
        A1["Agent 1"]
    end
    subgraph P2["Claude Code session (stdio process)"]
        A2["Agent 2"]
    end
    subgraph P3["DeepSeek Harness (HTTP)"]
        A3["Agent 3"]
    end
    A1 -->|MCP| S1[Adapter 1]
    A2 -->|MCP| S2[Adapter 2]
    A3 -->|"HTTP + Bearer"| S3[Adapter 3]
    S1 --> DB[("checklist.sqlite3<br/>WAL · BEGIN IMMEDIATE")]
    S2 --> DB
    S3 --> DB
    DB --> R["report.md / state.json"]
    N["Перенос: resume / export-import / общий data_dir"] -.-> DB
```

## 7. Хранилище и состояние

### 7.1 Раскладка данных

```
<data_dir>/                                  # CHECKLIST_LLM_MCP_DATA_DIR
├── registry.json                            # индекс проектов: key -> {path, last_used, title}
└── projects/<project_key>/                  # slugify(project), один уровень
    ├── checklist.sqlite3                     # единственный источник достоверности
    ├── ACTIVE                                # id активного чек-листа (неявный)
    └── checklists/<checklist_id>/
        ├── report.md                         # проекция
        └── state.json                        # проекция (экспорт)
```

`<data_dir>` по умолчанию: Windows `%LOCALAPPDATA%\checklist-llm-mcp`, macOS
`~/Library/Application Support/checklist-llm-mcp`, Linux `$XDG_DATA_HOME/checklist-llm-mcp` (или `~/.local/share/...`).

### 7.2 Единственный источник достоверности и проекции

- Чтение/запись — только SQLite через `storage.repository`.
- Проекции пишутся после `COMMIT` (или в той же сервисной операции). Ошибка записи проекции логируется,
  ответ содержит `projection_stale: true`, состояние не откатывается.
- На старте сервера и в `doctor` проекции сверяются с ожидаемым снимком по `report_hash`/`export_hash`.

### 7.3 Версионирование схемы и миграции

- `PRAGMA user_version` = `SCHEMA_VERSION` (v1). Миграции — функции `v1→v2`, … применяемые при открытии.
- Пропуск версии вперёд → `E_SCHEMA` с подсказкой обновить пакет.
- Экспорт: `export_schema = "checklist-llm/export/1"`; импорт проверяет схему.

### 7.4 Восстановление и перенос

| Сценарий | Механизм |
|----------|----------|
| Перезапуск stdio-процесса | SQLite на диске; `resume` по `ACTIVE` |
| Другой harness на той же машине | Общий `data_dir` и `project_key` (из cwd) |
| Другая машина | `checklist_export(format="json")` → `checklist_llm(action="import", payload=…)`. Или копия файла `.sqlite3` при остановленных процессах |
| Повреждённый файл | `doctor --rebuild` из последнего экспорта; проекции регенерируются |
| Утерянный `ACTIVE` | `checklist_get(checklist_id=…)` или список в ответе `resume` |

### 7.5 Конкурентность

См. ADR-006. Кратко: WAL + `BEGIN IMMEDIATE` + `busy_timeout` + оптимистическая ревизия + повтор с
`E_CONFLICT`; в процессе — thread-local соединения и глобальная блокировка на файл. Проверено на 16 потоках и
8 процессах без потерь (E2).

## 8. Отчётность (Markdown)

См. ADR-008. `domain/report.py` — чистая функция. Шаблон содержит: цель, сводку, таблицу задач, детали
(метод/результат/доказательства/блокировки), историю, «How to continue».

## 9. Обработка ошибок

| Слой | Механизм |
|------|----------|
| Домен | `DomainError(code, message, hint, details)`; коды `E_*` |
| Сервис | транзакция откатывается, состояние неизменно, ошибка пробрасывается |
| MCP-адаптер | `ToolError(f"{code}: {message}. {hint}")` → `isError: true`; `mask_error_details=True` скрывает стектрейс неожиданных ошибок |
| Уровень протокола | Неизвестный инструмент/невалидные аргументы — JSON-RPC validation error или `isError` от FastMCP (E1) |

Коды: `E_INPUT`, `E_NOT_FOUND`, `E_STATE`, `E_DEPENDENCY`, `E_EVIDENCE`, `E_FINALIZE`, `E_CONFLICT`,
`E_LIMIT`, `E_SCHEMA`, `E_BUSY`, `E_INTERNAL`, `E_METHOD_STYLE` (предупреждение, не ошибка).

## 10. Безопасность

См. ADR-009. Ключевое: stdout только для JSON-RPC, маскирование ошибок, slugify + containment для
`project_key`, bearer + Origin guard для HTTP, `/health` без auth, лимиты размеров, отсутствие shell/exec в
ядре.

## 11. Нефункциональные характеристики (целевые)

| Параметр | Цель | Основание |
|----------|------|-----------|
| Латентность `next/update/complete` | < 100 мс p95 | локальная SQLite, E2 (800 транзакций за 0.83 с ≈ 1 мс/транзакция) |
| Размер `next` | ≤ 4 КБ | E3 (снимок волны ~200 символов) |
| Схемы инструментов | ≤ ~3k оценок токенов | E3 |
| Память | < 100 МБ RSS | Python + FastMCP |
| Старт stdio | ≤ 3 с | smoke-тест |

## 12. Развёртывание

```mermaid
flowchart LR
    subgraph Local["Локально (основной сценарий)"]
        H["Harness process"] -->|"spawn: uvx checklist-llm-mcp"| S[stdio server]
        S --> FS[("%LOCALAPPDATA% / $XDG_DATA_HOME")]
    end
    subgraph Remote["Удалённо / облако (опция)"]
        C["MCP client"] -->|"HTTPS + Bearer"| RP["reverse proxy (TLS)"]
        RP -->|"http://127.0.0.1:8765/mcp"| U["uvicorn: checklist-llm-mcp serve --http"]
        U --> FS2[("локальный диск выката")]
    end
```

Требование HTTPS-прокси и запрет `0.0.0.0` без токена — ADR-009.
