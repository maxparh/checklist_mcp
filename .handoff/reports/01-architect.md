# Отчёт этапа 01 — Architect

- Проект: **Checklist LLM MCP**
- Роль: Architect
- Дата: 2026-12-01 (UTC)
- Статус: **завершён**, передача Developer
- Машиночитаемое состояние: `.handoff/STATE.json`; инструкция следующему агенту: `.handoff/HANDOFF.md`

---

## 1. Итог

Создан полный проектный базис для реализации без обращения к истории чата:

| Документ | Назначение | Объём |
|----------|------------|-------|
| `AGENTS.md` | постоянные инструкции агентов, роли, протокол передачи | 9 разделов |
| `docs/PROJECT.md` | 34 FR, 14 NFR, границы MVP, 12 AC | baselined |
| `docs/ARCHITECTURE.md` | C4-диаграммы, компоненты, пакет, 4 циклических диаграммы, хранилище, безопасность | 12 разделов |
| `docs/MCP_API.md` | контракт 8 инструментов, 3 ресурса, `instructions`, коды ошибок | полный |
| `docs/DATA_MODEL.md` | ER, матрица переходов, planner, события, DDL v1, инварианты | полный |
| `docs/COMPATIBILITY.md` | 6 harness × возможности, уровни достоверности, budgets | полный |
| `docs/TEST_STRATEGY.md` | пирамида тестов, каталог, сценарии, CI | полный |
| `docs/IMPLEMENTATION_PLAN.md` | 17 задач (D-01…D-17), граф зависимостей, вехи, риски | полный |
| `docs/adr/ADR-001…010` | 10 архитектурных решений | полный |

Плюс `.handoff/` (STATE, CHECKLIST, WORKLOG, HANDOFF, отчёты) и экспериментальная площадка `tmp/research/`.

## 2. Что исследовано и источники (2026-12-01)

- **MCP:** актуальная ревизия **2026-07-28**; изучены tools, stdio, streamable-http, skills (SEP-2640 Final), список схем ревизий.
  `modelcontextprotocol.io/specification/latest`, `…/2026-07-28/…`, `…/extensions/skills/overview`.
- **FastMCP:** **4.2.6** (PyPI, `requires_python>=3.11`, MCP SDK `mcp==2.3.0`); изучил server/tools/resources/testing/deployment/http/cli/install-mcp/whats-new.
- **Harness (6):** Codex (`developers.openai.com/codex/mcp`), OpenCode (`opencode.ai/docs/mcp-servers`),
  Claude Code (`code.claude.com/docs/en/mcp`), DeepSeek Harness (`github.com/deepseek-ai/deepseek-harness`),
  Hermes (`github.com/NousResearch/hermes-agent`, официальный сайт отдаёт 403), Pi (`docs.pi.dev/latest/mcp`).
- **Версии:** pydantic 2.14.4, pydantic-settings 2.16.3, pytest 9.2.0, pytest-asyncio 1.5.0, ruff 0.17.6, mypy 2.4.1, uvicorn 0.55.0.
- **Локальная среда:** Windows 10/11, Python **3.14.10**, `uv` отсутствует, git 2.56.1, Node 26/npm 11.

## 3. Принятые ключевые решения

1. **8 инструментов** по ТЗ; `checklist_update` (рабочие статусы) и `checklist_complete` (закрытие с доказательствами) разделены;
   `replan/import/reset` — действия `checklist_llm`. Обоснование и бюджеты — ADR-005 + E3.
2. **SQLite (WAL, `synchronous=FULL`, `BEGIN IMMEDIATE`, ревизии)** как единственный источник достоверности;
   Markdown/JSON — пересоздаваемые проекции; атомарная запись с Windows-fallback.
3. **Sessionless-состояние**: `checklist_id` необязателен (файл `ACTIVE` per project), совместимо с MCP 2026-07-28.
4. **Правила на сервере, поведение агента — в `instructions`** (+ ресурс-политика + `next_hint`); гейт финализации неустраним.
5. **Ядро без FastMCP**: `adapters/` — единственный слой, импортирующий фреймворк; проверяется архитектурными тестами.
6. **HTTP**: bearer обязателен, `host_origin_protection`, stateless, `/health` без auth.
7. **Распространение**: `uvx checklist-llm-mcp`, `python -m checklist_llm_mcp`, собственный `checklist-llm-mcp config <harness>`
   (у `fastmcp install` нет Codex/OpenCode/DSH/Hermes/Pi).

## 4. Эксперименты (реальные, воспроизводимые)

Площадка: `tmp/research/` (venv `.venv`, FastMCP 4.2.6). Скрипты и raw-выводы сохранены.

### E1 — FastMCP: контракт ответов, ресурсы, stdio
`probe_server.py`, `probe_client.py`. Результат (in-memory и stdio-субпроцесс):
- согласован протокол **2026-07-28**;
- `dict` → `structuredContent` + `content[0].text` (JSON совпадает);
- `ToolError` → `isError: true` с точным сообщением; Literal-нарушение → ошибка валидации;
- схемы плоские (`has_ref_in_schemas=false`), Literal → `enum`;
- `instructions` доставлены без искажений;
- ресурсы и шаблон `checklist://{checklist_id}/report` читаются.
**Вывод:** ADR-003/005/007 подтверждены прототипом.

### E2 — SQLite и файлы на Windows
`probe_sqlite.py`, `mp_worker.py`:
- 16 потоков × 50 RMW: **800/800**, 0 ошибок, `integrity_check=ok`, 0.83 с;
- 8 процессов × 25 RMW: **200/200**, 0 потерь;
- `os.replace` при открытом дескрипторе → `PermissionError [WinError 5]`; после закрытия — ok; in-place rewrite+fsync — ok.
**Вывод:** ADR-006 и fallback проекций подтверждены.

### E3 — бюджеты
`probe_budget.py`: verbose-схема инструмента ~1076 симв. / ~380 ед.; compact ~660 / ~281; волна ~204 симв.;
полный снимок 26 задач ~14 977 симв. → решение о снимках волн.

### E4 — HTTP
`probe_http.py`, `http_app_probe.py` (uvicorn):
- без токена → **401** (`WWW-Authenticate: Bearer`);
- чужой `Origin` → **403** (срабатывает раньше авторизации);
- с токеном FastMCP-клиент: `tools/list` + `call_tool` ok (протокол 2026-07-28); `/health` → 200.
**Вывод:** ADR-009 подтверждён прототипом.

### E5 — пути проекта
`probe_projects.py`: `../`, `CON`, `NUL`, кириллица, длинные имена — безопасно slugify без выхода за `data_dir`; `ACTIVE` заменяется.

### Проверка диаграмм
Все Mermaid-блоки (10) отрендерены локально через `@mermaid-js/mermaid-cli@11` (адаптер `tmp/research/mmdc_adapter.py`,
совместим с `mermaid.ink`) — **HTTP 200**, и через `https://mermaid.ink`. Найдены и исправлены 3 ошибки парсинга
(sequence: `;` вне скобок; ER: кавычки/`<br/>` в типах атрибутов).

## 5. Совместимость harness (кратко; детали — `docs/COMPATIBILITY.md`)

| | Codex | OpenCode | Claude Code | DSH | Hermes | Pi |
|---|---|---|---|---|---|---|
| stdio | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| HTTP | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| instructions | ✔ | ✔ | ? | ✔ | ? | ◐ |
| resources | ? | ✔ | ✔ | ✔ | ✔ | ✔ |
| prompts | ✘ | ✔ | ✔ | ✘ | ✔ | ✘ |
| sampling | ? | ? | ? | — | ✔ | ✘ |
| elicitation | ? | ✔ | ✔ | ✘ | ✔ | ✘ |

Все строки — **`documented`**, реальных запусков нет. Продукт опирается только на Tools (+ instructions).

## 6. Открытые вопросы (для владельца/следующих ролей)

1. **Лицензия** — предполагается MIT; нужно подтверждение.
2. **Публикация** (PyPI, репозиторий) — запрещена до явного разрешения.
3. **Ресурсы в Codex/Claude Code** — требует ручной проверки Reviewer (не критично для MVP).
4. **Статус `verified` для harness** — только после реальных запусков Reviewer.
5. **`uv` отсутствует локально** — пути `uv build`/`uvx` проверит Developer/CI.

## 7. Готовность к реализации

**Да, проект готов к фазе Developer.** Контракт инструментов, модель данных, схема БД v1, правила
жизненного цикла, коды ошибок, план (17 задач с DoD) и стратегия тестов описаны однозначно; архитектурные
гипотезы подтверждены прототипами на E1–E5. Первый шаг Developer — **D-01**.

## 8. Файлы этапа

Полный список — `.handoff/HANDOFF.md` §5 и `.handoff/STATE.json → files`, `experiments`. Журнал — `.handoff/WORKLOG.md`
(6 записей, включая инцидент с `-replace` и его восстановление).
