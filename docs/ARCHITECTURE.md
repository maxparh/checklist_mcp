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
        CLI["cli.py<br/>serve | doctor | export/import"]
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
        Rules["rules.py<br/>переходы, зависимости,<br/>доказательства, гейт"]
        Report["report.py<br/>Markdown рендер (чистая функция)"]
        Errors["errors.py<br/>DomainError(E_*)"]
        Policy["policy.py<br/>instructions + agent-policy текст"]
    end

    subgraph Storage["storage/ — персистентность"]
        Repo["repository.py<br/>SQLiteRepository,<br/>BEGIN IMMEDIATE, ревизии"]
        Migr["migrations.py<br/>schema v1…"]
        Proj["projection.py<br/>публикация пары по ревизии"]
        Paths["paths.py<br/>data_dir, project_id,<br/>защита путей"]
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
│   │   ├── rules.py           # матрица переходов, проверки зависимостей/доказательств
│   │   ├── planner.py         # NextPlanner: выбор волны, блокеры
│   │   ├── report.py          # render_report(snapshot) -> Markdown
│   │   ├── policy.py          # SERVER_INSTRUCTIONS + AGENT_POLICY (Markdown)
│   │   └── errors.py          # DomainError + коды E_*
│   ├── storage/
│   │   ├── __init__.py
│   │   ├── paths.py           # data dir, project UUID, atomic write
│   │   ├── db.py              # connection factory, PRAGMA, pool, lock, retry
│   │   ├── migrations.py      # SCHEMA_VERSION, migrate(conn)
│   │   ├── repository.py      # SqliteRepository (CRUD + events + revision)
│   │   └── projection.py      # атомарная публикация пары для ревизии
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
│   │   └── cli.py             # argparse: serve/doctor/export/import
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

Состояния: `draft`, `active`, `completed`, `abandoned`. Только последнее успешное
состояние `completed` проходит гейт из [модели](DATA_MODEL.md#3-жизненный-цикл-чек-листа).

```mermaid
stateDiagram-v2
    [*] --> draft: init start=false
    [*] --> active: init start=true
    draft --> active: activate
    draft --> abandoned: reset
    active --> active: add / update / complete / replan
    active --> completed: finalize при открытом гейте
    active --> active: finalize отклонён (E_FINALIZE)<br/>остаётся active
    active --> abandoned: reset / export+reset
    completed --> [*]
    abandoned --> [*]
    note right of completed
         Отчёт заморожен; правки запрещены
    end note
```

Правила:
- Только `activate` меняет `draft → active`, чтения не меняют состояние.
- `completed` неизменяем; точный повтор `finalize` возвращает сохранённую квитанцию.
- `finalize` на `draft`/`active` с незакрытыми требованиями → `E_FINALIZE`; состояние не меняется.

### 6.2 Жизненный цикл задачи

```mermaid
stateDiagram-v2
    [*] --> pending: checklist_llm(init)/checklist_add
    pending --> in_progress: start
    pending --> blocked: block
    in_progress --> blocked: block
    pending --> skipped: skip optional
    blocked --> skipped: skip optional
    in_progress --> skipped: skip optional
    in_progress --> completed: complete
    in_progress --> failed: fail
    blocked --> pending: reopen
    failed --> pending: reopen
    skipped --> pending: reopen
    completed --> pending: reopen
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
    A->>S: resume, затем init с проектной ревизией и request_id
    S->>DB: BEGIN IMMEDIATE<br/>insert checklist<br/>insert tasks<br/>append event<br/>COMMIT
    S-->>A: state

    loop пока есть волны
        A->>S: checklist_next(checklist_id)
        S->>DB: read data<br/>planner.wave()
        S-->>A: state, tasks, next_hint
        A->>S: update(start, task_id, method, expect_revision, request_id)
        S-->>A: сохранённый старт
        A->>A: выполняет задачи (инструменты harness)
        A->>S: complete(completed, task_id, result, evidence, expect_revision, request_id)
        S->>DB: BEGIN IMMEDIATE<br/>rules.check()<br/>update task<br/>append event<br/>COMMIT
        S-->>A: compact snapshot
    end

    A->>S: checklist_finalize(checklist_id, expect_revision, request_id)
    alt выполнен гейт модели
        S->>DB: commit state, history, receipt and report metadata
        S-->>A: state, report_hash, closed_at
        A->>S: checklist_export(format=markdown)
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
└── projects/<project_id>/                  # UUID, назначенный оператором
    ├── checklist.sqlite3                     # единственный источник достоверности
    └── checklists/<checklist_id>/
        └── <revision>/
            ├── report.md                     # проекция
            └── state.json                    # проекция (экспорт)
```

`<data_dir>` по умолчанию: Windows `%LOCALAPPDATA%\checklist-llm-mcp`, macOS
`~/Library/Application Support/checklist-llm-mcp`, Linux `$XDG_DATA_HOME/checklist-llm-mcp` (или `~/.local/share/...`).

### 7.2 Единственный источник достоверности и проекции

- Чтение/запись — только SQLite через `storage.repository`.
- После `COMMIT` финализации или по явному запросу CLI материализуется пара из одного
  согласованного снимка: временный соседний каталог, закрытие и fsync файлов, затем
  публикация переименованием каталога на том же диске. Каталог ревизии неизменяем;
  гонка той же ревизии завершается проверкой совпадения байтов. Читатель выбирает
  ожидаемую ревизию из SQLite, общей ссылки `latest` нет.
- Ошибка публикации оставляет прежние каталоги; `doctor` сообщает `projection_stale`
  и может регенерировать пару из SQLite. Никакой записи поверх открытого файла.
  MCP-успех финализации определяется транзакцией; его квитанция не меняется от состояния файлов.

### 7.3 Версионирование схемы и миграции

- `PRAGMA user_version` = `SCHEMA_VERSION` (v1). Миграции — функции `v1→v2`, … применяемые при открытии.
- Пропуск версии вперёд → `E_SCHEMA` с подсказкой обновить пакет.
- Экспорт: `schema = "checklist/snapshot/1"`; импорт проверяет схему и историю.

### 7.4 Восстановление и перенос

| Сценарий | Механизм |
|----------|----------|
| Перезапуск stdio-процесса | `resume` читает транзакционный указатель и список ID |
| Другой harness на той же машине | Одинаковые явно настроенные `data_dir` и `project_id` |
| Другая машина | MCP-снимок до 256 KiB либо CLI-файл до 16 MiB |
| Повреждённая БД | Отказ без автоматического восстановления; импорт проверенного снимка в новый каталог |

### 7.5 Конкурентность

WAL, короткие соединения, `BEGIN IMMEDIATE`, bounded busy. Сначала квитанция, потом
ревизия; при чтении одна read-транзакция. Один внешний исполнитель на открытый чек-лист.
E2 проверял инкременты SQLite, а продуктовые гонки относятся к приёмке.

## 8. Отчётность (Markdown)

См. ADR-008. `domain/report.py` — чистая функция. Шаблон содержит: цель, сводку, таблицу задач, детали
(метод/результат/доказательства/блокировки), историю, «How to continue».

## 9. Обработка ошибок

| Слой | Механизм |
|------|----------|
| Домен | `DomainError(code, message, hint, details)`; коды `E_*` |
| Сервис | транзакция откатывается, состояние неизменно, ошибка пробрасывается |
| MCP-адаптер | `isError: true`, JSON `{code,message,details}` согласно [API](MCP_API.md); неожиданное исключение маскируется как `E_STORAGE` |
| Уровень протокола | JSON-RPC ошибки транспорта и конверта; неверные аргументы известного инструмента — `E_INPUT` |

Коды и формат деталей — [MCP_API](MCP_API.md#0-соглашения).

## 10. Безопасность

См. ADR-009 и ADR-011: stdout только для JSON-RPC, приватный локальный каталог,
проверка границ всех путей и отказ для symlink/junction, один проект на токен
экземпляра, allowlist Host/Origin, loopback и TLS на прокси. Артефакты — текстовые
метки; ядро не открывает пути и URL.

## 11. Нефункциональные характеристики (целевые)

| Параметр | Цель | Основание |
|----------|------|-----------|
| Латентность `next/update/complete` | < 100 мс p95 | локальная SQLite, E2 (800 транзакций за 0.83 с ≈ 1 мс/транзакция) |
| Размер `next` | ≤ 4 КБ | E3 (снимок волны ~200 символов) |
| Схемы инструментов | целевой ориентир ~3k токенов | измерить предлагаемые схемы на реальных моделях |
| Память | < 100 МБ RSS | Python + FastMCP |
| Старт stdio | ≤ 3 с | smoke-тест |

## 12. Развёртывание

```mermaid
flowchart LR
    subgraph Local["Локально (основной сценарий)"]
        H["Harness process"] -->|"spawn: python -m checklist_llm_mcp"| S[stdio server]
        S --> FS[("%LOCALAPPDATA% / $XDG_DATA_HOME")]
    end
    subgraph Remote["Удалённо / облако (опция)"]
        C["MCP client"] -->|"HTTPS + Bearer"| RP["reverse proxy (TLS)"]
        RP -->|"http://127.0.0.1:8765/mcp"| U["uvicorn: checklist-llm-mcp serve --http"]
        U --> FS2[("локальный диск выката")]
    end
```

Требование HTTPS-прокси и запрет `0.0.0.0` без токена — ADR-009.
