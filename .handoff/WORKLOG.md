# WORKLOG — журнал работы над Checklist LLM MCP

Формат записи: см. `AGENTS.md` §4. Записи в хронологическом порядке (новые — в конце).
Время — UTC, ISO-8601.

---

## 2026-12-01T00:00:00Z | architect | Инициализация рабочей директории и артефактов передачи состояния

- task_id: T-A-00
- files_changed:
  - `AGENTS.md` (создан)
  - `.gitignore` (создан)
  - `.gitattributes` (создан)
  - `.handoff/CHECKLIST.md` (создан)
  - `.handoff/WORKLOG.md` (создан, этот файл)
  - `tmp/research/pyproject.toml` (создан — временная площадка экспериментов)
- method: осмотр директории (`Get-ChildItem -Force`), проверка версий (`python --version` → 3.14.10,
  `git --version` → 2.56.1.windows.1), проверка Git (`git status` → `fatal: not a git repository`),
  проверка наличия `uv`/`uvx` (`where.exe uv` → не найдено).
- checks:
  - `Get-ChildItem -Force` → директория пуста.
  - `git status` → репозиторий не инициализирован. Git-операции не выполнялись.
  - `where.exe uv` → uv локально отсутствует (исследование uv ведётся по документации/индексам пакетов).
- result: done
- next: T-A-01 — исследование спецификации MCP (уже загружены `modelcontextprotocol.io/specification/latest`
  и страницы 2026-07-28: `server/tools`, `basic/transports/stdio`, `basic/transports/streamable-http`).

## 2026-12-01T00:05:00Z | architect | Исследование MCP-спецификации, FastMCP 4 и шести harness (сбор первичных данных)

- task_id: T-A-01, T-A-02, T-A-03
- files_changed: [`.handoff/WORKLOG.md`]
- method: загрузка официальной документации через `webfetch` и `websearch`, проверка индексов пакетов через
  PyPI JSON API (`pypi.org/pypi/<pkg>/json`) и `pip index versions`. Официальные источники:
  - `modelcontextprotocol.io/specification/latest` → актуальная ревизия **2026-07-28**
    (schema.ts: `github.com/modelcontextprotocol/specification/blob/main/schema/2026-07-28/schema.ts`).
  - `modelcontextprotocol.io/specification/2026-07-28/server/tools`, `.../basic/transports/stdio`,
    `.../basic/transports/streamable-http`, `modelcontextprotocol.io/extensions/skills/overview`
    (SEP-2640 — Final), список схем репозитория (2024-11-05, 2025-03-26, 2025-06-18, 2025-11-25, 2026-07-28, draft).
  - `gofastmcp.com/docs/*` (welcome, what's-new, installation, servers/server, servers/tools, servers/resources,
    servers/testing, deployment/running-server, deployment/http, cli/install-mcp).
  - `developers.openai.com/codex/mcp`; `opencode.ai/docs/mcp-servers`;
    `code.claude.com/docs/en/mcp`; `github.com/deepseek-ai/deepseek-harness` (`docs/subsystems/mcp.md`,
    `packages/mcp/mcp-client/README.md`); `docs.pi.dev/latest/mcp`; `github.com/NousResearch/hermes-agent`
    (`website/docs/user-guide/features/mcp.md`, т.к. сайт отдаёт 403).
- checks:
  - `pypi.org/pypi/fastmcp/json` → 4.2.6, `requires_python=>=3.11`, зависимость `mcp==2.3.0` (через fastmcp-slim).
  - `pypi.org/pypi/mcp/json` → 2.3.0; `pydantic` → 2.14.4; `pydantic-settings` → 2.16.3; `ruff` → 0.17.6;
    `mypy` → 2.4.1; `uvicorn` → 0.55.0; `pytest` → 9.2.0.
  - `pip install --dry-run fastmcp==4.2.6` → разрешаются wheels на Python 3.14 (cp314 для зависимостей, напр. rpds-py-2026.9.1).
  - `python --version` → 3.14.10 (единственная установленная версия; `py -0p`).
- result: partial (сбор первичных данных; анализ и оформление — следующие задачи)
- next: финализировать ADR по версиям и протоколу; создать временное окружение `tmp/research/.venv` и проверить
  архитектурные гипотезы (схемы инструментов, structuredContent, ресурсы, stdio e2e, конкурентность SQLite, Windows-специфика).

## 2026-12-01T01:00:00Z | architect | Архитектурные эксперименты E1–E5 (FastMCP, SQLite, HTTP, бюджеты, пути)

- task_id: T-A-25 (+ входные данные для T-A-01…T-A-14)
- files_changed:
  - `tmp/research/pyproject.toml`, `probe_server.py`, `probe_client.py`, `probe_sqlite.py`, `mp_worker.py`,
    `probe_budget.py`, `probe_http.py`, `http_app_probe.py`, `probe_projects.py` (созданы)
  - `tmp/research/sqlite_result.json`, `budget_result.txt`, `http_result.txt`, `projects_result.txt` (вывод экспериментов)
- method: временный venv `tmp/research/.venv` (Python 3.14.10) с `fastmcp==4.2.6`, `pytest`, `pytest-asyncio`,
  `uvicorn`, `httpx`; скрипты запускались `.\.venv\Scripts\python.exe <script>`.
  - E1: in-memory `Client(transport=mcp)` + subprocess `PythonStdioTransport` (`probe_client.py`).
  - E2: 16 потоков × 50 и 8 процессов × 25 RMW-транзакций `BEGIN IMMEDIATE` на одном файле; `PRAGMA integrity_check`;
    `os.replace` при открытом дескрипторе на Windows.
  - E3: генерация схем «verbose»/«compact» и оценка размеров ответов (`probe_budget.py`).
  - E4: uvicorn + FastMCP http_app с `StaticTokenVerifier` и `host_origin_protection=True`; HTTP-запросы httpx.
  - E5: slugify/containment `project_key`, неявный `ACTIVE`, поиск VCS-корня.
- checks (реальные результаты):
  - E1: in-memory и stdio-процесс согласовали протокол `2026-07-28`; `structured_content=True`,
    `text == structured JSON`, `error_is_error=True` (`ToolError`), `has_ref_in_schemas=False`, `instructions_match=True`,
    ресурсы и шаблоны `checklist://…` читаются; неизвестный id отчёта → ошибка чтения.
  - E2: 800/800 и 200/200 инкрементов без потерь, `integrity_check=ok`; `os.replace` → `PermissionError [WinError 5]`
    при открытом дескрипторе, после закрытия — ok.
  - E3: verbose-схема 1076 симв. / ~380 против compact 660 / ~281; волна ~204 симв.; полный снимок 26 задач ~14 977 симв.
  - E4: без токена 401 (`WWW-Authenticate: Bearer`), чужой Origin 403 (даже без токена — guard раньше auth),
    с токеном FastMCP-клиент — `tools/list` + `call_tool` ok; `/health` 200.
  - E5: `../`, `CON`, `NUL`, кириллица корректно slugify; выхода за пределы `data_dir` нет; `ACTIVE` заменяется.
- result: done
- next: оформить `docs/PROJECT.md` (ниж. §§), `docs/ARCHITECTURE.md`, ADR-001…010, затем `docs/MCP_API.md`, `docs/DATA_MODEL.md`,
  `docs/COMPATIBILITY.md`, `docs/TEST_STRATEGY.md`, `docs/IMPLEMENTATION_PLAN.md`.

## 2026-12-01T02:30:00Z | architect | Директивные документы: PROJECT, ARCHITECTURE, ADR-001…010, DATA_MODEL, MCP_API, TEST_STRATEGY, COMPATIBILITY

- task_id: T-A-04, T-A-05…T-A-12, T-A-14, T-A-18, T-A-19, T-A-20, T-A-22
- files_changed:
  - `docs/PROJECT.md` (создан; FR-01…FR-34, NFR-01…NFR-14, границы MVP, AC-01…AC-12)
  - `docs/ARCHITECTURE.md` (создан; C4-контекст, компоненты, структура пакета, lifecycle-диаграммы, процессы)
  - `docs/adr/README.md`, `ADR-001…ADR-010` (созданы)
  - `docs/DATA_MODEL.md` (ER, перечисления, матрица переходов, planner, события, DDL v1, инварианты)
  - `docs/MCP_API.md` (8 инструментов, схемы, коды ошибок, ресурсы, `instructions`, контрактные тесты)
  - `docs/TEST_STRATEGY.md`, `docs/COMPATIBILITY.md` (матрица harness × возможности с уровнями достоверности)
- method: оформлено на основе исследования и экспериментов E1–E5; сверка с `docs/COMPATIBILITY.md` вместо
  произвольных утверждений; `git init -b main` (без коммитов и push) для фиксации состояния.
- checks:
  - `git status --short` → файлы присутствуют как untracked; репозиторий инициализирован, коммитов нет.
  - Внутренняя согласованность проверена чтением: FR-22 (8 инструментов) ↔ ADR-005 ↔ MCP_API §1–§8 ↔ TEST_STRATEGY §2.
  - Известный дефект: в нескольких местах требований до правки было 6 инструментов (исправлено на 8).
- result: partial (остались: IMPLEMENTATION_PLAN, HANDOFF/STATE, отчёт 01-architect, финальные проверки)
- next: `docs/IMPLEMENTATION_PLAN.md`, `.handoff/STATE.json`, `.handoff/HANDOFF.md`, `.handoff/reports/01-architect.md`.

## 2026-12-01T03:10:00Z | architect | План реализации, проверка Mermaid, восстановление IMPLEMENTATION_PLAN.md

- task_id: T-A-09, T-A-23
- files_changed:
  - `docs/IMPLEMENTATION_PLAN.md` (создан; D-01…D-17, граф, вехи, риски)
  - `docs/ARCHITECTURE.md`, `docs/DATA_MODEL.md` (исправлены Mermaid-диаграммы по результатам рендера)
  - `.gitignore` (добавлен `__pycache__/`/`*.pyc` — артефакты экспериментов)
- method:
  - Проверка всех Mermaid-блоков рендером через `https://mermaid.ink/svg/<base64url>` из `execute`.
  - Попытка массовой правки `IMPLEMENTATION_PLAN.md` через PowerShell `-replace` **испортила файл**
    (файл обнулился; ошибка: «аргумент для -replace должен быть только один» из-за массива строк).
    Файл восстановлен полной перезаписью тем же содержанием. Урок: не использовать `-replace` с
    PowerShell-переменными; массовые правки — через инструменты редактирования или Python-скрипты.
- checks:
  - Mermaid: 10 блоков; после правок — `ARCHITECTURE#1,2,3,6,7`, `DATA_MODEL#1`, `IMPLEMENTATION_PLAN#1` → HTTP 200.
    `ARCHITECTURE#5` (sequence) и `TEST_STRATEGY#1` нужно перепроверить (правка и 503 у mermaid.ink).
  - `Get-Item docs\IMPLEMENTATION_PLAN.md` → 0 байт после сбоя → восстановлен (полная перезапись).
- result: partial
- next: перепроверить оставшиеся диаграммы; создать STATE.json, HANDOFF.md, отчёт 01-architect.md.

## 2026-12-01T04:00:00Z | architect | Правка всех Mermaid-диаграмм с проверкой валидности; STATE.json

- task_id: T-A-09, T-A-26
- files_changed: `docs/ARCHITECTURE.md` (sequence-диаграмма), `docs/DATA_MODEL.md` (ER-диаграмма),
  `docs/IMPLEMENTATION_PLAN.md` (повторная запись: восстановление после порчи), `.handoff/STATE.json` (создан),
  `tmp/research/{mmdc_adapter.py,fix_er.py,fix_seq.py}` (проверочные скрипты)
- method:
  - Установлен локальный рендерер `@mermaid-js/mermaid-cli@11` в `tmp/research/.mmdc` (Node v26, npm 11).
  - Запущен локальный `mermaid.ink`-совместимый ASGI-адаптер (`tmp/research/mmdc_adapter.py`, uvicorn :8899),
    рендер всех диаграмм через `execute`.
  - Выяснено, что `mermaid.ink` и `mmdc` (mermaid 11.x) дают одинаковые ошибки парсинга.
  - Исправлено: sequence-диаграмма — многострочные тексты сообщений через `<br/>` (точки с запятой вне `()` —
    ошибка парсера); ER-диаграмма — убраны кавычки/`<br/>`/дефисы из типов атрибутов; `IMPLEMENTATION_PLAN.md`
    восстановлен повторной записью (см. предыдущую запись), затем перезаписан версией с исправленной диаграммой.
- checks:
  - local mermaid.ink (mmdc 11): ARCH#1..#7 (flowchart-v2, stateDiagram, sequence), DATA#1 (er), PLAN#1
    (flowchart-v2), TEST#1 (flowchart-v2) → **все HTTP 200**.
  - remote mermaid.ink: первые прогоны также 200 для flowchart/state после правок; sequence — исправлена
    (проверено локальным рендерером идентичной версии mermaid).
  - `json.load(.handoff/STATE.json)` → ok; 27 задач, 26 completed.
- result: done
- next: HANDOFF.md и отчёт `01-architect.md`.

## 2026-12-01T04:40:00Z | architect | Завершение этапа: HANDOFF, STATE, отчёт 01-architect, финальные проверки

- task_id: T-A-26
- files_changed: `.handoff/STATE.json` (T-A-26 → completed, next_role=developer), `.handoff/HANDOFF.md`,
  `.handoff/reports/01-architect.md`, `.handoff/CHECKLIST.md` (все T-A → done; этап 2–4 в ожидании),
  `.handoff/WORKLOG.md`
- method:
  - Созданы STATE.json (проверен `json.load`), HANDOFF.md, reports/01-architect.md.
  - Проверка целостности: подсчёт строк всех md/json; поиск символа замены (U+FFFD) в docs/ — 0; поиск
    разделителей `---` без обрамляющих пустых строк — нет.
  - Удалён `tmp/research/.mmdc/node_modules` (артефакт локального рендерера, не является исходником).
- checks:
  - `STATE.json` → valid JSON, 27 задач (26 completed, T-A-26 → completed после записи).
  - `Select-String '�'` по `docs/**` → 0 совпадений.
  - Mermaid: все 10 блоков → HTTP 200 (локальный mmdc 11 = mermaid 11.x) и remote mermaid.ink.
  - Git: `git init -b main`, 0 коммитов, push не выполнялся.
- result: done
- next: роль Developer — старт с D-01 по `.handoff/HANDOFF.md` §12.

### 2026-12-01T16:34:15Z | architecture_reviewer | Инвентаризация и проверка первичных источников
- task_id: T-AR-01
- files_changed: [`.handoff/STATE.json`, `.handoff/CHECKLIST.md`, `.handoff/HANDOFF.md`, `.handoff/WORKLOG.md`]
- method: `read` проектных документов и записей передачи, `Get-Content` ADR и raw-выводов; официальный веб через `webfetch` и `execute`/`fetch`, извлечение метаданных окружения.
- checks: `git status --short --branch --ignored` → `main`, 0 коммитов, документы untracked, `tmp/` ignored; `git remote -v` → пусто; поиск → HTTP 403, прямые официальные страницы MCP, FastMCP и шести harness доступны; локально Python 3.14.10, FastMCP 4.2.6, SDK 2.3.0.
- result: done
- next: T-AR-02 — сверить правила и сценарии; уточнить границы прототипных доказательств.

### 2026-12-01T16:39:49Z | architecture_reviewer | Архитектурный анализ и walkthrough
- task_id: T-AR-02
- files_changed: [`docs/review/ARCHITECTURE_REVIEW.md`, `docs/review/REQUIREMENTS_TRACEABILITY.md`, `docs/review/ARCHITECTURE_ISSUES.md`, `docs/review/SCENARIO_WALKTHROUGH.md`, `.handoff/STATE.json`, `.handoff/CHECKLIST.md`, `.handoff/HANDOFF.md`, `.handoff/WORKLOG.md`]
- method: сверка FR/AC с API, матрицами переходов, DDL, ADR и планом; моделирование 12 сценариев; повтор E1 на существующем venv без записи байткода.
- checks: `tmp/research/.venv/Scripts/python.exe -B tmp/research/probe_client.py` → два пробных инструмента, modern stdio и in-memory, JSON/structured совпали, ошибка enum без `E_INPUT`; E2–E5 прочитаны, не перезапускались. `git status --short --branch` → `main`, 0 коммитов.
- result: done
- next: T-AR-03 — итоговый отчёт, проверка ссылок/счётчиков, передача Architect.

### 2026-12-01T16:41:13Z | architecture_reviewer | Решение REJECTED и передача Architect
- task_id: T-AR-03
- files_changed: [`.handoff/reports/01b-architecture-review.md`, `.handoff/STATE.json`, `.handoff/CHECKLIST.md`, `.handoff/HANDOFF.md`, `.handoff/WORKLOG.md`]
- method: `patch` для отчёта и передачи; проверка артефактов встроенным Python-скриптом через `python -B -`.
- checks: валидный STATE, роль Architect, пять артефактов, пути относительных ссылок, 10 уникальных замечаний и согласованные счётчики, 12 сценариев, 12 оценок (средняя 6,33); `git status --short --branch --ignored` → `main`, 0 коммитов, документы untracked, `tmp/` ignored; `git remote -v` → пусто.
- result: done
- next: Architect устраняет ARCH-REV-001–005 и передаёт документы на повторную архитектурную приёмку.

### 2026-12-01T16:55:50Z | architecture_reviewer | Контрольная сверка базиса итерации 2
- task_id: T-AR2-01, T-AR2-02, T-AR2-03
- files_changed: [`docs/review/ARCHITECTURE_REVIEW_02.md`, `docs/review/ISSUE_VERIFICATION_MATRIX.md`, `.handoff/reports/01d-architecture-review.md`, `.handoff/STATE.json`, `.handoff/CHECKLIST.md`, `.handoff/HANDOFF.md`, `.handoff/WORKLOG.md`]
- method: поиск трёх файлов редакции через `Get-ChildItem -Force -Recurse`; сверка `resume` по API и архитектуре; исполнение SQL из модели через `python -B -` и SQLite `:memory:`.
- checks: файлы редакции не найдены; `git status --short --branch --ignored` → `main`, без коммитов; `git worktree list` → одна рабочая копия; `git ls-files`, `git show-ref`, `git remote -v` → пусто; вторая строка batch → `SQLITE_CONSTRAINT_UNIQUE`.
- result: done
- next: Architect предоставляет базис редакции 02 и закрывает ARCH-REV-001–005 по матрице; затем повторная приёмка.

### 2026-12-01T17:00:43Z | architect | Диагностика рабочей копии и подготовка базиса
- task_id: T-AR3-01
- files_changed: [`.handoff/WORKLOG.md`, `.handoff/STATE.json`, `.handoff/CHECKLIST.md`, `.handoff/HANDOFF.md`]
- method: `Get-Location`, `git rev-parse --show-toplevel`, `git status --short --branch --ignored`, `git ls-files`, `git worktree list`, `git show-ref`, `git reflog --all`, `git stash list`, `git fsck --full`, `git remote`; рекурсивный поиск трёх файлов; чтение обоих независимых ревью и реестра; проверка кандидатов через `Select-String` и ручная проверка совпадений; запуск исходного DDL через `python -B -`.
- checks: рабочая директория совпадает с корнем Git (`<workspace>`); единственный worktree, `main`, 0 коммитов, пустые индекс, refs, reflog, stash и remotes; `git fsck --full` сообщает отсутствие refs без найденных объектов ревизии. Три обязательных артефакта не найдены в проектных и временных каталогах. Контракт по-прежнему содержит `allow_failed` и waiver для required, DDL — `UNIQUE (checklist_id, client_ref)` на задаче. Python 3.14.10 / SQLite 3.50.4: первая строка batch вставлена, вторая дала `SQLITE_CONSTRAINT_UNIQUE`. Из четырёх совпадений при сканировании 34 кандидатов все оказались упоминаниями HTTP bearer; проверенные шаблоны ключей, паролей, локальных пользовательских путей, email и телефонов явных значений не выявили. `tmp/` содержит прототипы, venv, кэш и результаты запусков; исключён из базиса.
- result: blocked — заявленная редакция не подтверждена; вероятно, она не сохранена в этой копии либо была в недоступной рабочей копии. Точная причина не установлена. Согласование первого локального коммита необходимо до правок архитектуры, чтобы зафиксировать отклонённую редакцию.
- next: получить разрешение владельца на baseline; затем исправлять ARCH-REV-001–011 и повторить SQL-эксперимент.

Кандидаты первого локального коммита (34 файла; диагностика в существующих файлах `.handoff/` входит в базис):

```text
.gitattributes
.gitignore
.handoff/CHECKLIST.md
.handoff/HANDOFF.md
.handoff/STATE.json
.handoff/WORKLOG.md
.handoff/reports/01-architect.md
.handoff/reports/01b-architecture-review.md
.handoff/reports/01d-architecture-review.md
AGENTS.md
docs/ARCHITECTURE.md
docs/COMPATIBILITY.md
docs/DATA_MODEL.md
docs/IMPLEMENTATION_PLAN.md
docs/MCP_API.md
docs/PROJECT.md
docs/TEST_STRATEGY.md
docs/adr/ADR-001-runtime-and-python.md
docs/adr/ADR-002-protocol-versions.md
docs/adr/ADR-003-fastmcp-version.md
docs/adr/ADR-004-storage-sqlite.md
docs/adr/ADR-005-tool-surface.md
docs/adr/ADR-006-concurrency.md
docs/adr/ADR-007-agent-directives.md
docs/adr/ADR-008-markdown-report.md
docs/adr/ADR-009-http-security.md
docs/adr/ADR-010-distribution.md
docs/adr/README.md
docs/review/ARCHITECTURE_ISSUES.md
docs/review/ARCHITECTURE_REVIEW.md
docs/review/ARCHITECTURE_REVIEW_02.md
docs/review/ISSUE_VERIFICATION_MATRIX.md
docs/review/REQUIREMENTS_TRACEABILITY.md
docs/review/SCENARIO_WALKTHROUGH.md
```

### 2026-12-01T17:15:05Z | architect | Baseline и исправления 001–005
- task_id: T-AR3-01, T-AR3-02
- files_changed: [`.handoff/STATE.json`, `.handoff/CHECKLIST.md`, `.handoff/HANDOFF.md`, `.handoff/WORKLOG.md`, `docs/ARCHITECTURE.md`, `docs/DATA_MODEL.md`, `docs/MCP_API.md`, `docs/review/REVISION_CHECKLIST.md`, `docs/review/probe_batch_ddl.py`, `docs/review/BATCH_DDL_RESULT.md`]
- method: с разрешения владельца `git add` по проверенному списку и `git commit -m "docs: establish rejected architecture baseline"`; после отказа из-за незаданного автора использована локальная техническая идентичность через `git -c`. Далее `patch` для гейта, переходов, UUID/указателя, импорта и квитанций.
- checks: `git rev-parse HEAD` → `f832ba59a0ed0741b23af8f2a40bb79ff70a9441`, `git ls-tree` → 34 файла, `git status --porcelain` → пусто сразу после baseline; `git diff --check` → без ошибок; `python -B docs/review/probe_batch_ddl.py` → batch/replay/rollback/uniqueness успешно, `integrity_check=ok`, `foreign_key_check=[]`.
- result: done
- next: схемы MCP, проекции, границы доверия, план, тесты и handoff редакции.

### 2026-12-01T17:19:09Z | architect | Исправления 006–011 и передача редакции 02
- task_id: T-AR3-03, T-AR3-04
- files_changed: см. точный перечень файлов дельты в `.handoff/reports/01c-architecture-revision.md`.
- method: `patch` для ADR-011, требований, контракта, схем, плана, стратегии, handoff и матрицы; сверка 12 исходных сценариев с нормативными документами.
- checks: `probe_mcp_schema.py` под Python окружения исследования → 9 примеров, 8 tools, 10 отрицательных проверок, хэш Markdown совпал; повтор `probe_batch_ddl.py` → OK; `git diff --check` → без ошибок; Python-аудит: непустые обязательные артефакты, валидный STATE, 11 согласованных записей матрицы и чек-листа, относительные ссылки и точное совпадение 32 путей отчёта с Git-дельтой.
- result: done
- next: Architecture Reviewer повторяет проверки и выносит независимое решение; Developer ожидает.

### 2026-12-01T17:36:46Z | developer | Экспериментальный stdio MVP
- task_id: T-MVP-01, T-MVP-02
- files_changed: точный перечень в `.handoff/reports/02-developer.md`.
- method: сверка редакции 02 и контрактов, `patch` для ядра и адаптера FastMCP, сборка/установка `python -m pip install .`, продуктовый stdio через FastMCP Client; `codex app-server --stdio` с отдельным `CODEX_HOME`, `opencode --standalone mcp list` с изолированной конфигурацией.
- checks: pytest → 3 passed; Ruff, mypy и два probe → прошли; Codex `mcpServerStatus/list` → 8 инструментов checklist; OpenCode → `No MCP servers configured`.
- result: done — экспериментальный stdio срез; формальная архитектурная приёмка ожидается.
- next: Architecture Reviewer проверяет редакцию 02 относительно архитектурного базиса; D-01 заблокирован до решения.

### 2026-12-01T18:22:08Z | developer | Повторная проверка OpenCode, Ollama и Codex
- task_id: T-MVP-03
- files_changed: [`README.md`, `.handoff/STATE.json`, `.handoff/CHECKLIST.md`, `.handoff/HANDOFF.md`, `.handoff/WORKLOG.md`, `.handoff/reports/02-developer.md`]; локальные конфиги `opencode.json` и `.codex/config.toml` исключены в `.git/info/exclude`.
- method: `opencode.cmd mcp list`, вызовы MCP в текущей сессии, `ollama serve` и `ollama pull qwen3:1.7b`, `opencode run --format json`, прямой `/api/chat`, `codex app-server --stdio` в изолированном `CODEX_HOME`.
- checks: OpenCode CLI и Codex прочли общий ID на ревизии 1; OpenCode CLI получил вызов от Ollama; `E_FINALIZE` перед закрытием, затем `completed` на ревизии 8. Отдельная автоматизация Desktop GUI не выполнялась.
- result: done
- next: независимая архитектурная приёмка редакции 02.
### 2026-12-01T18:32:17Z | Reviewer | Архитектурная итерация 3 и независимая проверка stdio MVP
- task_id: T-REV3-01
- files_changed: [README.md, docs/COMPATIBILITY.md, docs/review/LLM_ACCEPTANCE_TEST_PLAN.md, .handoff/reports/03-reviewer.md, .handoff/HANDOFF.md, .handoff/STATE.json, .handoff/CHECKLIST.md, .handoff/WORKLOG.md]
- method: Раздельная сверка Git-базисов и walkthrough, read-only SQLite и журналы, тесты stdio, OpenCode CLI с Ollama и независимый Codex app-server JSON-RPC.
- checks: Два архитектурных probe, 3 pytest, Ruff check/format, mypy и mypy --platform linux прошли; SQLite integrity OK; OpenCode shared connected, standalone пуст; Ollama и Codex прочитали тот же ID на ревизии 8.
- result: done — архитектура принята; окончательная приёмка MVP ожидает исправлений и LLM-испытаний.
- next: Developer начинает D-01 и готовит продукт к независимой приёмке по отчёту.

### 2026-12-01T18:52:09Z | Developer | Базис, editable stdio, replan и CI
- task_id: D-01, D-10, D-14
- files_changed: [src/checklist_llm_mcp/core.py, src/checklist_llm_mcp/server.py, tests/test_storage.py, tests/test_architecture.py, uv.lock, .github/workflows/ci.yml, docs/testing/, .handoff/]
- method: Сверка Git и контрактов, чистая editable-установка, транзакционный replan в Store, создание lock и не-editable проверка.
- checks: uv sync и uv build — PASS; pytest — 5 passed; Ruff check/format src tests и mypy — PASS; GitHub Actions не запускался.
- result: partial
- next: Закончить негативные тесты гейта, затем импорт снимка и CLI.

### 2026-12-01T18:52:09Z | Developer | Негативные проверки гейта
- task_id: D-04
- files_changed: [tests/test_stdio.py, tests/test_storage.py, docs/testing/DEVELOPER_TEST_REPORT.md, .handoff/]
- method: Проверки stdio аргументов и обязательств, параметризованный тест отказа при blocked/failed и закрытия через reset.
- checks: pytest --basetemp=tmp/dev-gate-fixed — 7 passed.
- result: partial
- next: Импорт снимка и CLI; полная матрица переходов остаётся открытой.

### 2026-12-01T19:04:04Z | Developer | Перенос состояния и CLI round-trip
- task_id: D-12
- files_changed: [src/checklist_llm_mcp/, tests/test_snapshot.py, docs/MCP_API.md, .handoff/]
- method: Строгий разбор и проверка снимка, воспроизведение истории, транзакционная вставка и квитанция. CLI проверен subprocess в двух независимых SQLite-базах.
- checks: pytest — 9 passed; Ruff check и strict mypy — успешно; CLI — 389887 байт, равенство файлов и успешная финализация.
- result: done (`6840b05`)
- next: Блок 2, канонический Markdown и материализация пары проекций.

### 2026-12-01T19:21:25Z | Developer | Проекции, Doctor, HTTP и локальная регрессия
- task_id: D-06/D-09/D-13/D-15/D-17
- files_changed: [src/checklist_llm_mcp/, tests/, pyproject.toml, docs/usage/, docs/testing/, README.md, .handoff/]
- method: Рендер с историей, материализация после COMMIT, read-only SQLite для Doctor; FastMCP HTTP с временными БД и реальным MCP-клиентом; тесты аварии дочернего процесса и пагинации 200 задач.
- checks: Windows CPython 3.14.10: pytest — 14 passed, 1 skipped (право создания symlink); lock sync, Ruff check/format, strict mypy, wheel/sdist и запуск установленного entry point — успешно. OpenCode 2.4.3 через общий сервис и Ollama 1.7B выполнил MCP resume по точной подсказке; Codex не найден в PATH. CI вне Windows не запускалась.
- result: partial (`0506c2b`, `df433ad`, `6ee4eef`, `565da72`, `61f13f2`)
- next: Закрыть AC-06, граничные и конкурентные сценарии, замерить wire/p95 и повторить Codex app-server.

### 2026-12-01T20:04:45Z | Developer | Финальная стабилизация и передача
- task_id: D-02/D-06/D-09/D-12/D-13/D-15/D-17
- files_changed: [src/checklist_llm_mcp/__main__.py, src/checklist_llm_mcp/projection.py, tests/, scripts/, docs/testing/, README.md, docs/COMPATIBILITY.md, .handoff/]
- method: Приостановка старого писателя на rename, инъекция ошибок и реальный аварийный выход; границы через FastMCP, CLI, HTTP и SQLite; сырые строки stdio с таймингом в 30 повторах; Codex RPC с отдельным CODEX_HOME, OpenCode CLI через общий сервис. Ранее изменённые файлы оставлены в рабочем дереве.
- checks: установленный wheel — 39 passed, 1 skipped (WinError 1314); lock sync, wheel/sdist, CLI, Ruff и strict mypy прошли. Round-trip 389 887 Б; длинный журнал 5 999 событий; Codex обнаружил 8 tools и прочитал состояние; OpenCode подключён, модельный повтор не вызвал tool.
- result: done / READY_FOR_REVIEW (`4850711`, `7048ee6`, отчёт 06 и отдельные артефакты).
- next: Reviewer / Tester: независимая оценка AC-06, остальные среды и LLM-приёмка; см. HANDOFF.
### 2026-12-01T20:43:00Z | Reviewer | Git-базис и первый независимый прогон
- task_id: T-MVP-ACCEPTANCE-01
- files_changed: [.handoff/STATE.json, .handoff/CHECKLIST.md, .handoff/HANDOFF.md, .handoff/WORKLOG.md, docs/testing/evidence/acceptance-01/]
- method: Git-инвентаризация, uv sync в новом окружении, FastMCP Client и ручное чтение Markdown.
- checks: HEAD 974cd7c; lock-sync exit 0; review_probe.py exit 0; описание задачи отсутствует в отчёте.
- result: partial
- next: Свести регрессию, платформы, MCP и модельные проверки.
### 2026-12-01T22:08:12Z | Reviewer | Решение независимой MVP-приёмки
- task_id: T-MVP-ACCEPTANCE-01
- files_changed: [.handoff/STATE.json, .handoff/CHECKLIST.md, .handoff/HANDOFF.md, .handoff/WORKLOG.md, .handoff/reports/07-reviewer-mvp-acceptance.md, docs/COMPATIBILITY.md, docs/testing/]
- method: свежий wheel, регрессия, FastMCP in-memory и независимые процессы, benchmark, ручное чтение Markdown, OpenCode/Ollama, Codex RPC, сверка контрактов и handoff.
- checks: pytest 39/0/1; Ruff и mypy exit 0; CLI 389887 байт; два процесса подтвердили конфликт и replay; после reopen MCP import отклоняет собственный снимок; checklist приёмки финализирован на ревизии 26.
- result: done (Technical MVP REJECTED; три HIGH; LLM и L7 имеют открытые проверки)
- next: Developer исправляет MVP-REV-001–003 и возвращает свежий wheel Reviewer.

### 2026-12-02T10:54:19Z | Release Engineer | Подготовка v0.1.0-alpha
- task_id: T-ALPHA
- files_changed: [src/, tests/test_snapshot.py, pyproject.toml, uv.lock, README.md, README.ru.md, AGENT_INSTALL.md, AGENTS.md, examples/, docs/usage/agent.md, scripts/smoke_alpha.py, CONTRIBUTING.md, SECURITY.md, CHANGELOG.md, RELEASE_NOTES.md, RELEASE_READINESS.md, .handoff/]
- method: Точечные правки рендера и replay, uv lock и сборка, установка в чистые окружения, протокольный и модельный сценарии, git grep по доступной истории и снимок git archive.
- checks: pytest 40 passed / 1 skipped; Ruff и mypy прошли; wheel/sdist и CLI прошли; stdio восстановил 1/3 и сформировал Markdown для 3/3; OpenCode CLI — модель выполнила 3/3 в одной сессии.
- result: blocked (технический кандидат проверен; публикация ожидает решения о лицензии)
- next: Владелец утверждает лицензию и публикует публичный снимок по RELEASE_READINESS.md.
