# Независимое архитектурное ревью Checklist LLM MCP

2026-12-01 · этап 1b · **REJECTED** · следующая роль **Architect**.

Python, самостоятельный FastMCP и SQLite подходят продукту. Старт реализации преждевременен: в пяти блокирующих замечаниях требуется решение по обязательным задачам, переходам, идентификации состояния, переносимому снимку и конкурентным операциям. Это решения о корректности продукта и границах доверия. [Реестр](ARCHITECTURE_ISSUES.md) · [Трассировка](REQUIREMENTS_TRACEABILITY.md) · [12 сценариев](SCENARIO_WALKTHROUGH.md).

## Базис и первичные источники

Изучены `AGENTS.md`, семь основных документов `docs/`, индекс и ADR-001–010, четыре файла `.handoff/`, отчёт архитектора, правила Git и `tmp/research/` (инвентарь, pyproject, E1, материалы E2–E5 и следы Mermaid). На момент инвентаризации Git: `main`, unborn HEAD, без remote; проектные документы untracked, `tmp/` ignored. Реализации, тестов продукта, CI и lock-файла ещё нет. Эксперименты присутствуют локально; наличие в будущем clone не гарантировано.

| Официальный источник, просмотрен 2026-12-01 | Что подтверждает и предел |
|---|---|
| [MCP latest](https://modelcontextprotocol.io/specification/latest), [tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools), [stdio](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/stdio), [Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http) | Latest ведёт на 2026-07-28; tools, JSON Schema, structured output/text, ошибки, transport framing и Origin; современный discovery и совместимость со старой эрой. Ни одна аннотация не обеспечивает авторизацию или управление генерацией. |
| [FastMCP tools](https://gofastmcp.com/docs/servers/tools), [HTTP](https://gofastmcp.com/docs/deployment/http), [PyPI FastMCP](https://pypi.org/pypi/fastmcp/4.2.6/json), [slim](https://pypi.org/pypi/fastmcp-slim/4.2.6/json), [SDK](https://pypi.org/pypi/mcp/2.3.0/json) | FastMCP 4.2.6 и slim требуют Python ≥3.11, SDK 2.3.0 ≥3.10; slim extras требуют `mcp>=2.3.0,<3.0.0`. Python 3.12–3.14 совместим по ограничениям; весь resolver/OS-матрица не проверены. Guard, stateless HTTP, типизация и tool-ошибки доступны; точную форму ошибок/схем проверять на pin. |
| [Codex](https://developers.openai.com/codex/mcp) (redirect на [официальный CLI guide](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)) | stdio, Streamable HTTP, bearer. Реакция конкретной версии и конфигурации на инструкции/structured output в этом ревью не тестировалась. |
| [OpenCode V2](https://opencode.ai/docs/), [MCP servers](https://opencode.ai/docs/mcp-servers) | `mcp.servers`, local stdio/remote HTTP, modern probe и fallback; `codemode:false` открывает прямые tools; инструкции в system prompt с оговоркой permissions. |
| [Claude Code](https://code.claude.com/docs/en/mcp) | stdio, Streamable HTTP, modern и legacy runtime. Доступность транспорта не доказывает показ server instructions агенту. |
| [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/subsystems/mcp.md) ([raw документация](https://raw.githubusercontent.com/deepseek-ai/deepseek-harness/master/docs/subsystems/mcp.md)) | stdio/HTTP, согласование SDK, scoped tool loading и инструкции в системном контексте. |
| [Hermes Agent](https://github.com/NousResearch/hermes-agent/blob/main/website/docs/user-guide/features/mcp.md) ([raw документация](https://raw.githubusercontent.com/NousResearch/hermes-agent/main/website/docs/user-guide/features/mcp.md)) | local stdio и remote HTTP; не подтверждена необходимость или одинаковая подача server instructions. |
| [Pi Coding Agent](https://docs.pi.dev/latest/mcp) | stdio/HTTP, разные режимы выдачи инструментов, modern/legacy, `structuredContent` доступен в результате скрипта; не переносить это автоматически на direct модельный контекст. |

Поиск `websearch` вернул HTTP 403; официальные страницы и метаданные проверены прямыми GET (`webfetch` и `execute`/`fetch`, HTTP 200). Предыдущие отрицательные утверждения о возможностях клиента нельзя выводить из одного отсутствующего абзаца документации. Точные версии harness, тесты legacy-клиентов и поведение локальной модели остаются открытыми. FastMCP берёт на себя транспорт; приложение может оставаться stateless независимо от старой транспортной сессии. Протокольные расширения, prompts/resources и UI клиента не обязательны для рабочего цикла.

### Что проверено экспериментально

- Независимо повторено: `$env:PYTHONDONTWRITEBYTECODE='1'; tmp/research/.venv/Scripts/python.exe -B tmp/research/probe_client.py`. Python 3.14.10, FastMCP 4.2.6, SDK 2.3.0, Pydantic 2.14.4. Два игрушечных инструмента: in-memory и stdio согласовали 2026-07-28; structured + JSON text, `ToolError` как `isError`, ресурсы читаются; in-memory instructions совпали. Есть предупреждения о camelCase атрибутах. Тип `dict[str,Any]` даёт только open object schema, неверный enum вызывает Pydantic validation error без `E_INPUT`. E1 не проверяет все 8 инструментов, legacy или реальный harness.
- E2–E5: изучены исходные доказательства архитектора; повторного запуска не было. `sqlite_result.json`: 800/800 и 200/200, `integrity_check=ok`, Windows replace не проходит с открытым файлом. `budget_result.txt`: ориентировочная эвристика, не токенизация малых моделей. `http_result.txt`: 401/403/health и успешный SDK-запрос modern; ручной запрос с разрешённым Origin вернул 400 по причине обязательных `_meta`, а не подтвердил полный сценарий allowlist. `projects_result.txt`: containment на примерах, видны коллизии slug. Mermaid-рендер не повторялся.
- Уровни: транспорты и поля harness — `documented`; указанные примитивы — `prototype-tested` в конкретных опытах; `verified` для продукта/реальных harness отсутствует. Производительность, объём реальных схем, поведение моделей и перенос между harness — проверяемые предположения.

## Решения, риски и простые альтернативы

| Решение | Оценка и альтернатива |
|---|---|
| Слои domain/services/storage/adapters, Python + Pydantic | Разделяют правила, IO и wire-валидацию, позволяют тестировать в памяти и делить ядро CLI/MCP. Сохранить; датаклассы в домене возможны, но не нужны ради чистоты. Не вводить универсальные интерфейсы репозитория и новые зависимости без второго backend. FastMCP и server dependencies не должны импортироваться ядром. GUI исключён; при будущем GUI использовать те же сервисы. |
| SDK modern + legacy, stdio и HTTP | Практично: не писать negotiation или JSON-RPC вручную. Сначала вертикальный stdio smoke, затем обязательный по AGENTS HTTP. HTTP — loopback, явный bearer/Origin/Host, TLS на прокси и понятная область доступа; без RBAC, OAuth и SaaS. |
| SQLite per-project, журнал и транзакция | Решает долговременное состояние с минимальной инфраструктурой. JSON как авторитет усложняет concurrency; отдельная СУБД избыточна. Одна транзакция на мутацию, `BEGIN IMMEDIATE`, bounded busy, согласованный snapshot чтения, миграция под блокировкой и отказ на будущей версии. Thread-local + глобальный lock требует обоснования; простой короткоживущий connection допускает опору на SQLite. Не использовать WAL поверх общей сетевой FS. |
| Активное состояние и повтор | Неявный ID экономит аргумент; отдельные `ACTIVE` и `registry.json` усложняют crash recovery и изоляцию. Указатель в SQL, явные ID и небольшой список доступных чек-листов в том же проекте решают задачу без координации файлов. Для внешней работы достаточно явно задать режим одного исполнителя, если атомарное владение не входит в MVP. |
| Волны и 8 инструментов | Имена короткие, специализированные; `get` и `next` упрощают восстановление. Один универсальный инструмент раздул бы union-схему и усложнил approval. Сохранить 8; сокращать объём, сохраняя поля. Не добавлять aliases и сложные профили до замеров. |
| Инструкции, ресурсы, подсказки | Переносимый минимум — описания tools и hints. Ресурс остаётся справкой, `instructions` полезны при наличии поддержки. Никакая из возможностей MCP не удерживает LLM в цикле и не заставляет harness использовать инструмент. Серверный гейт применяется только к сохранённому состоянию. |
| Отчёт и перенос | Чистый рендер тестируем, JSON и Markdown — проекции. Рендерить по требованию и на финализации; хранить обязательные метаданные итоговой версии. `doctor` полезен для проверки/регенерации, автоматический rebuild повреждённой БД без надёжной резервной копии не нужен. |
| Дистрибуция | Локальный wheel/venv и 6 статических сниппетов достаточны. Генератор/автозапись конфигов, публикационные операции, `fastmcp.json` и расширенный release CI не должны задерживать MVP. |

## Контракты инструментов

Все имена укладываются в правила MCP. Общие `checklist_id?`, `project?`, `profile` требуют единообразной области и схемы; передаваемый проект не является авторизацией. Контракт иллюстративен: нет канонических схем обязательных/условных полей, null/omit, реакции на лишние поля и всех форм выхода. Допустимо оставить плоский JSON object и валидировать условия действий в сервисе; вложенность `plan:[{acceptance_criteria:[...], depends_on:[...]}]` — реальная и уместная. Для tool-ошибок нужен код + ограниченные поля (`task_id`, причины) и короткая подсказка; формат ошибки аргументов отличать от JSON-RPC ошибок. Таблица — поверх общих соглашений API.

| Tool | Вход → выход | Проверки, повторы и эффекты |
|---|---|---|
| `checklist_llm` | `action` обязателен; `goal/plan`, `payload/keep_ids`, `reason`, `start` по ветвям → Wave/`found:false`/abandoned | Ясно обозначить, что план составляет модель из цели, включая критерии и ссылки на узлы. Определить scope, конфликт активного плана, повтор `init/import/reset`, отличие `resume` от создания. `replan/reset` меняют состояние и требуют честной destructive-аннотации. |
| `checklist_get` | `task_id?`, `include_history?` → снимок/одна задача | Read-only: определить форму одиночного результата и предел истории, дать способ дочитать после усечения. Format в `include_history` должен позволять понять, что было изменено. |
| `checklist_next` | `max_tasks=3`, 1…10 → Wave, ready/blocked/done/completed | Снимок без мутации, детерминированный порядок, пригодные задачи и причины. Если удобнее показывать начатые, различить возобновление и выдачу нового пункта. `done` должен совпадать с гейтом. |
| `checklist_add` | `tasks` (1–25), `after?`, `client_ref?` → Wave + `added` | Проверять `after`, ссылки в batch и полный DAG; определить batch replay и конфликт ключа, не перераспределять ID. |
| `checklist_update` | `task_id`, рабочий `status?`, поля/`expect_revision?` → Wave + task/warnings | Определить типы правок и разрешённые поля по состояниям; whitespace, no-op, evidence append/retry, reopen и блок в одном контракте. `update` пишет старт до действий harness. |
| `checklist_complete` | `task_id`, outcome, условно method/result/evidence/reason, revision → Wave + task + флаг готовности | Поддерживает failed/retry и blocked; матрица должна решить допустимые исходные состояния и повтор. Непустые строки и ссылки не доказывают качество. Требуется правило о ранее приложенном evidence и лимите полного списка. |
| `checklist_finalize` | `summary?`, `allow_failed?` → итог, paths, hash, report или `E_FINALIZE` | Утвердить строгий gate, убрать обход для обязательных; сохранять summary, время и ревизию. Повтор возвращает прежний итог, конкуренция не замораживает чужой снимок. |
| `checklist_export` | обязательный `format`, `include_events?` → bytes/hash/content/path | Read-only для логического состояния, но текущий контракт пишет файлы и допускает событие: разделить/переаннотировать. Для deterministic export определить timestamp, checksum и ревизию; path сервера не равен скачанному файлу. |

Путь happy path заполним только checklist tools со стороны **учёта**; фактическая работа требует обычных инструментов harness, независимая оценка — проверки/ревью снаружи. Для 4–12B базово `2+3N` вызовов (init + next/start/complete на пункт + finalize), плюс `get`, если критерии не видны. Использование возвращаемой волны снижает число `next` до `2+2N` в простом сценарии; короткий критерий/`get(task_id)` нужен перед работой. Одинаковые поля в обоих профилях проще, чем `id/rev/next` против `checklist_id/revision/next_hint`. `task:{...}` с max-length полями и 50 evidence, длинные blockers/export и дублирование payload в `content` резко увеличивают контекст; нужны бюджеты UTF-8 по фактическим результатам, усечение с указанием продолжения и измерение tool-choice/ошибок на реальных моделях. Результат проверки заявлять как «данные зарегистрированы», а не как «критерии объективно выполнены».

## План и тестовая стратегия

D-01→ядро/хранилище→сервисы→адаптер — разумный порядок; фазовые DoD, тесты импортов, negative cases и golden помогают. Порядок не устраняет зависимость D-04/D-08 от спорных контрактов; реализация сейчас заморозит неправильные переходы, DDL, перенос и ревизии. Архитектор должен согласовать 001–005 и обновить контракт/ADR/AC. Далее ранний сквозной stdio сценарий на Windows и Linux; затем достаточные проекции, HTTP и совместимость. Оценку 12–13 дней пересчитать после закрытия неопределённостей; ошибка DoD с «пустым pytest»: обычный pytest с нулём собранных тестов даёт exit 5, нужен реальный smoke.

| Семейство | Что есть и что уточнить в приёмке |
|---|---|
| Unit и negative | Матрица 36 переходов, граф, зависимости, обязательные поля, waiver, Markdown; добавить отсутствующий метод, зависимый reopen, skipped edge, запрет подмены required, отсутствие мутаций `next`/отказа. |
| Storage/persistence | Создание, миграции, stress и restart описаны; проверить одновременно v0→v1, будущую и повреждённую схему, consistent snapshot, уникальность ключа batch и правильный ID. |
| State recovery | Restart и export round-trip описаны; runtime kill вокруг COMMIT, потерянный ответ, stale проекции, потеря ключа и snapshot на другом `data_dir` >256 КБ нужны отдельно. |
| MCP protocol / FastMCP integration | in-memory, golden, stdio subprocess, HTTP запланированы. Добавить явный modern/legacy сценарий, stdout framing, минимальный вызов без resources, корректный API error/структурированные данные и limits. |
| Cross-harness и cross-platform | В стратегии ручные кейсы на шести harness, но AC-03 — два stdio процесса; добавить реальный OpenCode→Codex с одной ревизией/ID. 3 ОС заявлены, набор комбинаций и версия ОС должны совпадать с PROJECT/ADR; e2e Windows и Linux, осознанно документировать уровень macOS. |
| Security и NFR | Имеются 401/403, stdout и traversal; добавить проверку allowed Host/Origin с валидным запросом, чужого проекта, symlink/junction, лимитов импорта и приватности. Привязать budgets, flaky timings и p95 к допустимому размеру плана. |

### Оценки

| Направление | /10 | Обоснование |
|---|---:|---|
| Соответствие требованиям | 6 | Основной workflow есть, строгая обязательность нарушена. |
| Техническая реализуемость | 8 | Фреймворк и SDK подходят; legacy и полная версия CI требуют проверки. |
| Качество архитектуры | 7 | Хорошие границы ядра; отдельный `ACTIVE` нарушает атомарность. |
| Качество MCP API | 5 | Понятные операции; расходятся переходы, схемы и семантика повторов. |
| Пригодность для локальных LLM | 5 | Полезны волны; двойной формат и большие вложенные ответы повышают нагрузку. |
| Надёжность хранения | 6 | SQLite даёт транзакции; указатель, проекции и импорт недоопределены. |
| Переносимость между harness | 6 | Стандартные транспорты документированы; ключи и большой перенос не закрыты. |
| Безопасность | 6 | Хорошие базовые меры; не определены области проектов, лимиты и обработка данных. |
| Тестируемость | 8 | Изолированное ядро и каталог тестов; gap crash/legacy/cross-harness. |
| Готовность плана реализации | 5 | Порядок логичен, блокирующие контракты требуют переделки до старта. |
| Соответствие границам MVP | 7 | Нет GUI/LLM/ORM; лишняя дистрибуция и сложность проекций. |
| Качество передачи контекста | 7 | Документация подробная, временные доказательства и несогласованности ограничивают воспроизводимость. |

Средняя: **6,33/10**. Замечания: **0 CRITICAL, 5 HIGH, 4 MEDIUM, 1 LOW, 0 SUGGESTION**. Решение основывается на HIGH, а не на средней оценке.
