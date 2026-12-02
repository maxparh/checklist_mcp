# HANDOFF — Architecture Review

## Alpha v0.1.0-alpha — технический кандидат проверен

Публичная open-source публикация заблокирована до утверждения лицензии
владельцем. Проверенный пакет и публичный снимок находятся в `dist/`.
Кандидат: `7ea5e905ec4e1728da711292822c92620d3cd2ca`.
См. [готовность и команды публикации](../RELEASE_READINESS.md) и
[отчёт](reports/09-alpha-release.md). Следующее действие владельца —
утвердить лицензию и публиковать только публичный снимок. Решение полной
приёмки MVP ниже сохранено; повторная приёмка для Alpha не требуется.

## Независимая MVP-приёмка 01

**REJECTED**, следующая роль — **Developer**. Проверенный базис:
`main` / `974cd7c8fdf08b0f08f807f8cccaf3783f4fbe31`. На свежем wheel
39 passed, 0 failed, 1 skipped. Независимые проверки выявили три HIGH:
описание задачи отсутствует в Markdown, Windows ACL не проверяются,
собственный снимок после `reopen` не импортируется.

1. Открой [реестр](../docs/testing/MVP_ISSUES.md) и воспроизведи каждый дефект; методы и вывод в [отчёте прогона](../docs/testing/INDEPENDENT_TEST_REPORT.md).
2. Исправь MVP-REV-001–003; добавь проверки файла Markdown, Windows ACL и переноса снимков с уже записанным reopen. Сохрани старые report hash и историю.
3. Собери свежий wheel, проверь установленную редакцию, повтори pytest, Ruff и strict mypy. Передай пакет Reviewer для повторной приёмки.

LLM: PARTIALLY_VERIFIED; оба направления передачи AWAITING_USER_TEST.
[Инструкция владельцу](../docs/testing/CROSS_HARNESS_TEST_RESULTS.md).
[Отчёт Reviewer](reports/07-reviewer-mvp-acceptance.md) и матрицы приёмки,
платформ и совместимости актуализированы; доказательства сохранены в `docs/testing/evidence/acceptance-01/`.
Открытые проверки перечислены в отчёте. Предыдущие правки сохранены; коммитов нет.

## Финальная стабилизация: передача Reviewer / Tester

**READY_FOR_REVIEW**, окончательная приёмка открыта. На Windows 11 / 3.14.10
установленный wheel: **39 passed, 1 skipped** (WinError 1314). Пройдены Ruff,
strict mypy, lock sync и сборка. Проверен прямой Codex RPC; OpenCode CLI
подключён, повтор с моделью не вызвал целевой tool.

Начни с [отчёта стабилизации](reports/06-developer-final-stabilization.md).
Повтори команды матрицы ОС/Python, оцени Markdown вручную по AC-06 и выполни
план LLM-приёмки. Не засчитывай пропуск symlink и конфигурацию CI как успешный
запуск; перечень остальных ограничений — в отчёте. Git: `main`, сравнение
`54a4c89..974cd7c`; существовавшие до этапа локальные правки сохранены.
В рабочем дереве по-прежнему шесть ранее изменённых файлов (README,
COMPATIBILITY и четыре файла `.handoff/`) и два ранее неотслеживаемых
артефакта независимого ревью. Дополнения к этим шести файлам оставлены
локально вместе с предыдущими правками.

## Developer Continuation 02

**PARTIALLY_COMPLETED**. `main`: перенос `6840b05`, проекции `0506c2b`,
Doctor `df433ad`, HTTP `6ee4eef`, бюджеты `565da72`, crash recovery `61f13f2`.
Windows / CPython 3.14.10: 14 passed, 1 skipped, Ruff и strict mypy прошли,
wheel и sdist собраны; CLI round-trip 389 887 байт, HTTP обнаружил 8 tools.
Следующая роль — **Developer**: расширить AC-06 и проверки SQLite/путей,
выполнить предельные тесты переноса, wire/p95 и повтор Codex. Подробные
результаты и порядок работы — в [отчёте продолжения](reports/05-developer-mvp-continuation.md).

## Developer: промежуточная реализация

Статус **PARTIALLY_COMPLETED**, следующая роль пока Developer.
Базис `main` / `cc4a789ad37a103961a394069923c44f63b8d4ab`.
См. [отчёт](reports/04-developer-mvp.md) и
[матрицу](../docs/testing/MVP_REQUIREMENTS_TRACEABILITY.md).
Воспроизвести на чистом окружении: `uv sync --locked --extra dev --no-editable`,
`uv run --no-sync pytest -q`, `uv run --no-sync mypy`.
Следующий результат: переносимый архив с атомарным импортом,
проверкой истории и CLI round-trip более 256 KiB.

## Передача после итерации 3

Редакция 02 принята; D-01 открыт. Экспериментальный stdio MVP воспроизведён, окончательная приёмка продукта открыта. [Отчёт ревьюера](reports/03-reviewer.md) содержит решение по ARCH-REV-001–011 и перечень исправлений. Git: `main`, исходный HEAD `cc4a789ad37a103961a394069923c44f63b8d4ab`; изменения ревью не закоммичены, реализация и тесты не изменены.

**Следующая роль — Developer.** Начни с D-01, затем сверяй задачи с отчётом и `docs/TEST_STRATEGY.md`. Перед независимой приёмкой приложи результаты CI, проверок переноса/HTTP/SQLite и доказательства по [плану LLM-испытаний](../docs/review/LLM_ACCEPTANCE_TEST_PLAN.md). Открыты причина `--standalone`, измерения лимитов и реальные LLM-процесс/передача; Desktop отдельно не проверялся. Обновлены README, матрица совместимости и четыре файла handoff; добавлены отчёт и план испытаний.

## Историческая передача перед итерацией 3

> **Текущее состояние:** экспериментальный stdio MVP реализован по отдельному разрешению владельца. Три теста прошли. При повторной проверке общий сервис OpenCode, установленный CLI с Ollama и Codex app-server прочитали один чек-лист; финализация прошла на ревизии 8. См. [отчёт Developer](reports/02-developer.md) и [инструкцию запуска](../README.md). Базис реализации: `1fcb50138a17e00476bd1ae1ec03a545ebdbf824` (`main`).
>
> Следующая роль — **Architecture Reviewer**. D-01 остаётся заблокированным. Ниже — инструкция независимой приёмки редакции 02; сравнивай только архитектурные refs. Для отдельного воспроизведения MVP установи `.[dev]`, запусти `python -m pytest -q` и сверь ограничения с отчётом.

1. Прочитай [отчёт](reports/01c-architecture-revision.md), [редакцию](../docs/review/ARCHITECTURE_REVISION_02.md) и [матрицу](../docs/review/ISSUE_RESOLUTION_MATRIX.md).
2. Baseline `f832ba59a0ed0741b23af8f2a40bb79ff70a9441`; ref редакции: `git log -1 --format=%H -- .handoff/reports/01c-architecture-revision.md`. Проверь статус и diff между ними. Полный список дельты — в отчёте.
3. Запусти `python -B docs/review/probe_batch_ddl.py` и под Python с `jsonschema` команду `python -B docs/review/probe_mcp_schema.py`; сверь вывод. Пройди 12 walkthrough, особенно шесть HIGH. Проверь допущения по одному исполнителю, лимитам и CLI-переносу.
4. Опубликуй решение ревью **в рабочих файлах handoff**; D-01 открывается только после независимой приёмки. Новых тестов продукта в этой редакции нет.

## Историческая передача после итерации 2

Контрольная сверка: пакет редакции 02 не найден в рабочей копии, включая игнорируемые каталоги; других Git worktree и ref нет. Повтор DDL подтвердил конфликт batch. Решение и роль не изменились.

Цель: независимо перепроверить десять замечаний. Метод: сверка реестра с контрактами, повтор пяти walkthrough и исполнение опубликованного DDL в SQLite `:memory:`. Вторая строка одного batch отклонена ограничением UNIQUE. В доступном дереве десять `UNRESOLVED`, из них пять HIGH; документы редакции 02 отсутствуют (ARCH-REV-011). Оценки не изменились.

Созданы `docs/review/ARCHITECTURE_REVIEW_02.md`, `docs/review/ISSUE_VERIFICATION_MATRIX.md`, `.handoff/reports/01d-architecture-review.md`; обновлены четыре handoff-файла. Git: `main`, без коммитов и remotes.

**Следующее действие Architect:** помести три заявленных документа редакции 02 и согласованные изменения контрактов в доступное дерево; укажи проверяемый базис. Закрой пять HIGH по матрице: запрети обход финализации, согласуй переходы, закрепи транзакционную идентичность проекта/чек-листа, специфицируй переносимый архив и идемпотентность. Приложи результаты walkthrough и верни проект на архитектурную приёмку. Остальные замечания остаются в матрице. Инструкции прежних этапов ниже сохранены для истории.
> Машиночитаемое состояние: `.handoff/STATE.json`; отчёт и артефакты: `.handoff/reports/01b-architecture-review.md`, `docs/review/`.

## Историческая передача после первого ревью

1. Прочитать `AGENTS.md`, `.handoff/STATE.json`, `docs/review/ARCHITECTURE_REVIEW.md` и `docs/review/ARCHITECTURE_ISSUES.md`.
2. Закрыть обязательные ARCH-REV-001–005: согласовать строгий гейт, матрицу состояний, проект/активный ID, схему импорта и семантику ревизий/повторов. Каждый критерий и связанный D-этап указан в реестре.
3. Синхронизировать PROJECT, MCP_API, DATA_MODEL, ARCHITECTURE, затронутые ADR и тестовые критерии. Решения по MEDIUM — до соответствующих D-задач. Изменения оформить по протоколу AGENTS.
4. Повторить моделирование 12 сценариев, сверить AC-02/03/04/08 и пройти повторную приёмку архитектуры перед переходом к Developer. Для проверки состояния: `python -m json.tool .handoff/STATE.json`, `git status --short --branch --ignored`; итоговые критерии продуктовых тестов сверить по реестру.

Открытые вопросы: модель разрешений на исключения из плана, режим конкурентной работы, legacy и реальная матрица harness, лицензия и релиз по решению владельца. Официальные источники и ограничения — в основном ревью, E1 повторён; E2–E5 изучены по артефактам. Git: `main`, 0 коммитов, без remote, базовые файлы untracked, `tmp/` игнорируется. Изменены `STATE.json`, `CHECKLIST.md`, `WORKLOG.md`, `HANDOFF.md` в `.handoff/`; добавлены `.handoff/reports/01b-architecture-review.md` и четыре файла `docs/review/`.

## Предыдущая передача Architect → Developer (историческая запись)

Указания ниже сохранены для контекста и не заменяют актуальную передачу выше.

> Файл читается первым после `AGENTS.md`. Машиночитаемое состояние: `.handoff/STATE.json`.
> Обновлено: 2026-12-01 (UTC).

---

## 1. Текущая роль и этап

- **Была:** Architect (этап `1-architecture`).
- **Статус:** завершён; **Developer (этап `2-development`) ещё не начинал**.
- **Следующая роль:** **Developer**.
- **Состояние Git:** инициализирован `git init -b main`, **0 коммитов**, ничего не запушено.

## 2. Цель этапа (Achieved)

Создать полный комплект документов: требования, архитектура, контракт MCP, модель данных, совместимость
harness, стратегия тестирования, план реализации и ADR — достаточный для реализации без обращения к истории чата.

## 3. Выполненные задачи

Все задачи `T-A-00 … T-A-26` (T-A-26 — этот файл) завершены или завершаются в документе отчёта.
Полный список и артефакты — `.handoff/STATE.json → tasks`, человекочитаемо — `.handoff/CHECKLIST.md`.

## 4. Методы выполнения (кратко, реальные действия)

1. **Исследование.** `webfetch`/`websearch` официальной документации: MCP spec `2026-07-28` (tools, stdio,
   streamable-http, skills), FastMCP 4 (`gofastmcp.com`), Codex (`developers.openai.com/codex/mcp`),
   OpenCode (`opencode.ai/docs/mcp-servers`), Claude Code (`code.claude.com/docs/en/mcp`), DSH (`github.com/deepseek-ai/deepseek-harness`),
   Hermes (`github.com/NousResearch/hermes-agent`, т.к. сайт отдаёт 403), Pi (`docs.pi.dev/latest/mcp`).
   Версии пакетов — PyPI JSON API.
2. **Эксперименты** `E1…E5` в `tmp/research/` (venv `.venv`, FastMCP 4.2.6, pytest, uvicorn):
   - E1: FastMCP-клиент in-memory и stdio-субпроцесс — structured output, ToolError, ресурсы, инструкции, протокол 2026-07-28.
   - E2: конкурентность SQLite (16 потоков × 50, 8 процессов × 25), Windows `os.replace` при открытом файле.
   - E3: бюджеты токенов схем/ответов.
   - E4: HTTP 401/403/Origin guard/health через uvicorn.
   - E5: slugify/containment путей проекта, файл `ACTIVE`.
3. **Проектирование:** документы `docs/*` и ADR-001…010.
4. **Проверка диаграмм:** рендер всех Mermaid через локальный `mermaid.ink`-совместимый адаптер (mmdc 11)
   и через `https://mermaid.ink` — все блоки валидны (см. WORKLOG).

## 5. Изменённые/созданные файлы

```
AGENTS.md
.gitignore  .gitattributes
docs/PROJECT.md
docs/ARCHITECTURE.md
docs/IMPLEMENTATION_PLAN.md
docs/MCP_API.md
docs/DATA_MODEL.md
docs/COMPATIBILITY.md
docs/TEST_STRATEGY.md
docs/adr/README.md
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
.handoff/STATE.json  .handoff/CHECKLIST.md  .handoff/HANDOFF.md  .handoff/WORKLOG.md
.handoff/reports/01-architect.md
tmp/research/…        (эксперименты, в .gitignore)
```

## 6. Подтверждающие артефакты

| Артефакт | Что подтверждает |
|----------|------------------|
| `.handoff/reports/01-architect.md` | итог этапа, результаты экспериментов, открытые вопросы |
| `tmp/research/*.json` / `*.txt` | E1–E5 (raw outputs) |
| `docs/COMPATIBILITY.md` §11 | что проверено кодом, а что только `documented` |
| `.handoff/WORKLOG.md` | хронология, команды, проверки |

## 7. Принятые решения (кратко)

1. **Python ≥ 3.12, uv, lock-файл; FastMCP 4.2.6 pinned** (ADR-001, ADR-003).
2. **MCP 2026-07-28 + legacy** через SDK/FastMCP; состояние не привязано к сессии (ADR-002).
3. **SQLite — единственный источник достоверности**, Markdown/JSON — проекции (ADR-004).
4. **8 инструментов** (как в ТЗ): `checklist_llm/get/next/add/update/complete/finalize/export`; `replan/import/reset`
   — действия внутри `checklist_llm`; `update` и `complete` разделены (ADR-005).
5. **Ответы — компактные «снимки волны»**; `profile="local"` для малых моделей (держать в MVP).
6. **Правила на сервере, а не в промпте**: гейт `finalize`, доказательства, зависимости, waiver (FR-07…FR-17).
7. **Конкурентность**: WAL + `BEGIN IMMEDIATE` + ревизии + `busy_timeout` (ADR-006).
8. **HTTP**: bearer обязателен, `host_origin_protection`, stateless, `/health` без auth (ADR-009).
9. **Инструкции агенту**: `instructions` (первый абзац ≤ 512) + ресурс `checklist://policies/agent-policy` + `next_hint` (ADR-007).
10. **Распространение**: `uvx checklist-llm-mcp`, `python -m checklist_llm_mcp`, сниппеты для шести harness (ADR-010).

## 8. Результаты проверок

- Mermaid: все диаграммы валидны (mmdc 11 / mermaid.ink compatible) — HTTP 200.
- `STATE.json` — валидный JSON.
- **Код продукта не писался** — тесты/линт/типизация ещё не запускались (нет `src/`).
- Совместимость harness — **только `documented`**; прототипных проверок в реальных harness нет.

## 9. Известные проблемы и ограничения

1. Ни один harness не проверен реальным запуском → нельзя писать «проверено».
2. Resources в Codex/Claude Code не подтверждены явно — сервер не полагается на них.
3. `instructions` в Claude Code и Hermes не документированы явно → политика дублируется описаниями инструментов и `next_hint`.
4. Pi по умолчанию (`codemode`) не показывает инструменты модели прямо — в примерах задавать `exposure:"direct"`.
5. `uv` на машине Architect отсутствует — пути `uv build`/`uvx` пока не проверены локально (проверятся Developer/CI).
6. Локальная платформа — Windows 10/11, Python 3.14; Linux/macOS проверяются только в CI.
7. Файл `docs/IMPLEMENTATION_PLAN.md` был ошибочно обнулён PowerShell `-replace` при массовой правке. Восстановлен; содержимое проверено.
8. Не использовать PowerShell `-replace`/`-ireplace` для правки файлов — это стало причиной пункта 7; массовые
   правки — через `edit`/Python-скрипты.
9. Ответ модели может быть в урезанном виде; проверять файлы на диске (`read`/`grep`) перед выводами.
10. Сервер `checklist_llm` ещё не реализован — Architect вёл состояние вручную; после реализации продукта
    протокол `.handoff/` можно вести через сам MCP (отдельная задача после MVP).

## 10. Незавершённые задачи

- Все задачи Architect завершены; передаются Developer: **D-01 … D-17** (`docs/IMPLEMENTATION_PLAN.md`).
- Ответственный: Developer. Начинать с **D-01**.

## 11. Состояние Git

```text
branch: main (git init -b main)
commits: 0
remotes: нет
push: запрещён без разрешения
```

Если владелец разрешит, Developer/Reviewer могут сделать первый коммит `docs: architect baseline`.

## 12. Точная инструкция следующему агенту (Developer)

1. **Прочитай** в порядке: `AGENTS.md` → `.handoff/HANDOFF.md` (этот файл) → `.handoff/STATE.json` →
   `docs/PROJECT.md` → `docs/ARCHITECTURE.md` → `docs/MCP_API.md` → `docs/DATA_MODEL.md` → `docs/IMPLEMENTATION_PLAN.md`
   → `docs/TEST_STRATEGY.md`.
2. **Проверь среду:** Python ≥ 3.12; желательно `uv`. Создай `pyproject.toml` по ADR-001/ADR-003 (`fastmcp==4.2.6`).
3. **D-01…D-02:** скелет `src/checklist_llm_mcp/`, CLI, `scripts/check_architecture.py`, CI; пути/конфиг.
4. **D-03…D-07:** домен (`domain/`), 100% матрица переходов, planner, `render_report`, `policy.py`.
5. **D-08…D-09:** SQLite (`storage/`), миграции, репозиторий; проекции с Windows fallback.
6. **D-10…D-13:** сервисы и `WaveSnapshot`.
7. **D-14…D-15:** адаптер FastMCP (ровно 8 инструментов + 2 ресурса), HTTP с guard.
8. **D-16…D-17:** сниппеты шести harness, e2e, пакет; отчёт `.handoff/reports/02-developer.md`.
9. **После каждого значимого действия** — обновляй `STATE.json`, `CHECKLIST.md`, `WORKLOG.md`, `HANDOFF.md`
   (AGENTS.md §4).
10. **Не меняй** контракт инструментов/схему данных без ADR. **Не публикуй** пакет и не делай `git push`.
11. **Остановись** на передаче Reviewer: `next_role = "reviewer"` в `STATE.json`.

### Замечания по написанию кода (из экспериментов)

- FastMCP-адаптер: возвращать `dict`; ошибки — `ToolError("<CODE>: <message>. Hint: …")`; `mask_error_details=True`.
- `Client(transport=mcp)` для контрактных тестов; `PythonStdioTransport(script_path=...)` для stdio-e2e.
- На Windows: файлы проекций писать через временный файл и `os.replace`, при `PermissionError` — in-place rewrite + `fsync`.
- SQLite: `isolation_level=None`, явные `BEGIN IMMEDIATE … COMMIT`, `busy_timeout=5000`, WAL, `synchronous=FULL`,
  thread-local соединения + глобальный lock на файл.
- `project_key`: slugify + проверка `candidate.parent == root` после `resolve()`.
- `mcp` SDK v2 переименовал поля в snake_case (`input_schema`, `uri_template`) — в тестах не использовать устаревшие имена.
