# MCP API — контракт инструментов и ресурсов

- Версия контракта: `mcp-api/1.0` (этап Architect)
- Дата: 2026-12-01
- Связанные: [PROJECT §4](PROJECT.md), [ADR-005](adr/ADR-005-tool-surface.md), [ADR-007](adr/ADR-007-agent-directives.md),
  [DATA_MODEL](DATA_MODEL.md), [TEST_STRATEGY](TEST_STRATEGY.md)

Контракт реализуется `adapters/mcp_server.py` поверх сервисов. Все инструменты:
- возвращают **object** (FastMCP формирует `structuredContent` и дублирует его JSON в `content[0].text` — проверено E1);
- объявляют `outputSchema` (object, без `$ref` — E1);
- ошибки бизнес-логики → `ToolError` → `isError: true` с текстом `"<CODE>: <message> Hint: <hint>"`;
- не зависят от протокольной сессии (ADR-002): `checklist_id` необязателен при наличии `ACTIVE`.

---

## 0. Общие соглашения

**Идентификаторы.** `checklist_id`: `^cl_[0-9a-f]{16}$`. `task_id`: `^T-\d{3,}$`.

**Необязательные общие аргументы** (есть у всех инструментов):
| Аргумент | Тип | Назначение |
|----------|-----|------------|
| `checklist_id` | `str \| None` | если `None` — берётся активный чек-лист проекта; если активного нет → `E_NOT_FOUND` |
| `project` | `str \| None` | переопределить `project_key` (по умолчанию env/cwd) |
| `profile` | `"default" \| "local"` | `local` — расширенные подсказки и максимально короткие ответы (малые модели) |

**Снимок волны (WaveSnapshot)** — компактный ответ мутирующих инструментов:
```json
{
  "checklist_id": "cl_0123456789abcdef",
  "revision": 17,
  "checklist_status": "active",
  "progress": {"required_open": 3, "total": 10, "completed": 7, "required_total": 8},
  "wave": [
    {"id": "T-004", "title": "Research FastMCP docs", "priority": "high", "required": true, "depends_on": []}
  ],
  "blocked": [{"id": "T-007", "reason": "Нет доступа к API"}],
  "next_hint": "Call checklist_complete with evidence for T-004, then checklist_next."
}
```
Замечание: `profile="local"` (малые модели) использует сокращённый формат `{id, rev, status, wave:[{id,title}],
blocked:<int>, next}` — см. §1 (`plan`), §3 (`checklist_next`) и `docs/adr/ADR-005`. Размер `default` ≤ 4 КБ;
полный список — только `checklist_get`/`checklist_export`.

**Коды ошибок:** `E_INPUT`, `E_NOT_FOUND`, `E_STATE`, `E_DEPENDENCY`, `E_EVIDENCE`, `E_FINALIZE`,
`E_CONFLICT`, `E_LIMIT`, `E_SCHEMA`, `E_BUSY`, `E_INTERNAL`, `E_METHOD_STYLE` (предупреждение в `warnings`).

---

## 1. `checklist_llm` — точка входа

Назначение: создать чек-лист из готового плана, получить/восстановить, заменить план, импорт, сброс.

**Annotations:** `readOnlyHint=false, destructiveHint=false, idempotentHint=false, openWorldHint=false`.

### Вход (плоская схема)

| Аргумент | Тип | Обяз. | Описание |
|----------|-----|-------|----------|
| `action` | `Literal["init","resume","replan","import","reset"]` | да | операция |
| `goal` | `str \| None` (1..4000) | да для `init/replan` | цель пользователя дословно |
| `plan` | `list[PlanTask] \| None` | да для `init/replan` | задачи плана |
| `start` | `bool` (по умолч. `false`) | нет | сразу перевести в `active` |
| `payload` | `str \| None` | для `import` | JSON экспорта |
| `keep_ids` | `bool` (по умолч. `false`) | для `import` | сохранить исходные id |
| `reason` | `str \| None` | для `reset` | причина |

```json
"PlanTask": {
  "title": "str, 1..200",
  "description": "str?",
  "acceptance_criteria": ["str"],
  "depends_on": ["T-001"],
  "priority": "low|medium|high|critical",
  "required": "bool"
}
```
`depends_on` ссылается на **номер задачи в списке плана** с нуля (`"0"`, `"1"`) ИЛИ на уже выданные id
(`"T-001"`). Сервер нормализует индексы в id (`T-001`, `T-002`, …).

### Выход

| action | Output |
|--------|--------|
| `init` | `WaveSnapshot` + `created: true` + `tasks_created: int` |
| `resume` | `WaveSnapshot` + `found: bool` — **не ошибка**, если активного чек-листа нет: возвращается `{"found": false, "projects": [...], "next_hint": "Call checklist_llm(action='init', goal=..., plan=[...])."}`; список `projects` — не более 10 последних ключей с активными чек-листами |
| `replan` | `WaveSnapshot` + `removed: int` + `kept: [task_id]` (удалены только `pending`-задачи, не имеющие зависимых в работе) |
| `import` | `WaveSnapshot` + `imported_tasks: int` |
| `reset` | `{"checklist_id", "status":"abandoned", "revision"}` |

### Ошибки
- `E_INPUT` — пустая цель, пустой план, `title` или критерии пустые, > 200 задач (`E_LIMIT`).
- `E_STATE` — `replan`/`init` при активном `in_progress` (для `init` — предложение `action="replan"`).
- `E_SCHEMA` — импорт несовместимой версии.
- `E_STATE` — `replan` при наличии `in_progress`-задач не удаляет их (они и их зависимые остаются;
  в ответе `kept: [...]`).

### Пример
```json
// запрос
{"action": "init", "goal": "Перевести проект на PyPI-пакет", "start": true,
 "plan": [
   {"title": "Проанализировать текущий pyproject", "acceptance_criteria": ["Список полей собран"]},
   {"title": "Собрать wheel", "acceptance_criteria": ["twine check проходит"], "depends_on": ["0"]}
 ]}
// ответ (фрагмент)
{"checklist_id": "cl_0123456789abcdef", "revision": 1, "checklist_status": "active",
 "progress": {"required_open": 2, "total": 2, "completed": 0, "required_total": 2},
 "wave": [{"id": "T-001", "title": "Проанализировать текущий pyproject", "priority": "medium",
           "required": true, "depends_on": []}],
 "blocked": [], "next_hint": "Call checklist_update(status='in_progress') for T-001, do the work, then checklist_complete.",
 "created": true, "tasks_created": 2}
```

---

## 2. `checklist_get` — полный снимок (read-only)

**Annotations:** `readOnlyHint=true, idempotentHint=true`.

### Вход
| Аргумент | Тип | Обяз. |
|----------|-----|-------|
| `checklist_id` | `str \| None` | нет |
| `include_history` | `bool` (по умолч. `false`) | нет |
| `task_id` | `str \| None` | нет (детали одной задачи) |

### Выход
```json
{
  "checklist_id": "cl_…", "goal": "…", "status": "active", "revision": 17,
  "created_at": "…", "updated_at": "…",
  "progress": {"required_open": 3, "total": 10, "completed": 7, "required_total": 8},
  "tasks": [
    {"id": "T-001", "title": "…", "status": "completed", "priority": "high", "required": true,
     "depends_on": [], "acceptance_criteria": ["…"], "method": "…", "result": "…", "evidence": ["…"],
     "blocked_reason": null, "waived_reason": null, "updated_at": "…"}
  ],
  "history": [{"seq": 12, "revision": 5, "kind": "task.status", "task_id": "T-002", "at": "…"}]  // только при include_history
}
```
Ограничение: ≤ 256 КБ; при превышении — `tasks` обрезаются с `truncated: true` и подсказкой использовать
`checklist_next`/`checklist_export`.

## 3. `checklist_next` — следующая волна (read-only)

**Annotations:** `readOnlyHint=true, idempotentHint=true`.

### Вход
| Аргумент | Тип | Обяз. |
|----------|-----|-------|
| `checklist_id` | `str \| None` | нет |
| `max_tasks` | `int` 1..10 (по умолч. 3) | нет |

### Выход
`WaveSnapshot` + `"done"`-статус:
```json
{"checklist_id": "cl_…", "revision": 17, "checklist_status": "active",
 "status": "ready",                    // ready | blocked | done | completed
 "wave": [{"id": "T-004", "title": "…", "priority": "high", "required": true, "depends_on": []}],
 "blocked": [{"id": "T-007", "reason": "…"}],
 "progress": {...},
 "next_hint": "Do T-004. Complete with method+evidence via checklist_complete, then call checklist_next."}
```
`status`:
- `completed` — чек-лист уже завершён;
- `done` — обязательные задачи закрыты, но `checklist_finalize` ещё не вызван → `next_hint` = вызвать `finalize`;
- `blocked` — волны нет, остались обязательные задачи, все они заблокированы → перечислить причины и что нужно;
- `ready` — есть задачи.

## 4. `checklist_add` — добавить задачи

### Вход
| Аргумент | Тип | Обяз. | Описание |
|----------|-----|-------|----------|
| `tasks` | `list[PlanTask]` (1..25) | да | новые задачи |
| `after` | `str \| None` | нет | вставить после задачи (по порядку) |
| `client_ref` | `str \| None` | нет | идемпотентность: повтор с тем же `client_ref` не дублирует |

### Выход
`WaveSnapshot` + `"added": ["T-011", "T-012"]`. Ошибки: `E_INPUT` (пусто), `E_STATE` (чек-лист completed),
`E_DEPENDENCY` (неизвестная зависимость), `E_LIMIT` (> 200 задач).

## 5. `checklist_update` — изменить задачу без закрытия

### Вход
| Аргумент | Тип | Обяз. | Описание |
|----------|-----|-------|----------|
| `task_id` | `str` | да | |
| `status` | `Literal["pending","in_progress","blocked"] \| None` | нет | разрешены только «рабочие» статусы (закрытие — `complete`) |
| `method` | `str \| None` | при `in_progress/blocked` | что будет/делается |
| `blocked_reason` | `str \| None` | при `blocked` | |
| `result` | `str \| None` | нет | промежуточный результат |
| `evidence` | `list[str] \| None` | нет | добавить доказательства (append) |
| `priority`, `title`, `description`, `acceptance_criteria` | | нет | до начала работы |
| `expect_revision` | `int \| None` | нет | оптимистическая проверка |

### Выход
`WaveSnapshot` + `"task": {...}` (обновлённая задача) + `"warnings": ["E_METHOD_STYLE: …"]` при эвристике
«мыслительного» типа.

Ошибки: `E_STATE` (переход запрещён/задача completed), `E_DEPENDENCY` (при `in_progress` с открытыми
зависимостями), `E_CONFLICT`.

## 6. `checklist_complete` — закрыть задачу

### Вход
| Аргумент | Тип | Обяз. | Описание |
|----------|-----|-------|----------|
| `task_id` | `str` | да | |
| `status` | `Literal["completed","failed","blocked","skipped"]` | да | результат завершения |
| `method` | `str` (1..8000) | при `completed/failed/skipped` | фактические действия |
| `result` | `str \| None` | при `completed/failed` | результат/причина неудачи |
| `evidence` | `list[str]` (1..50) | при `completed` | подтверждения |
| `blocked_reason` | `str \| None` | при `blocked` | причина и условие разблокировки |
| `waiver_reason` | `str \| None` | при `skipped` + `required` | обоснование отказа |
| `expect_revision` | `int \| None` | нет | |

### Выход
`WaveSnapshot` + `"task": {...}` + `"checklist_ready_to_finalize": bool`.

Правила:
- `completed`: `method` + `result` + ≥1 `evidence` + все зависимости закрыты →
  иначе `E_EVIDENCE` / `E_DEPENDENCY`.
- `failed`: `method` + `result`; задача остаётся в чек-листе и в `blocked`-секции отчёта.
- `skipped` для `required`: обязателен `waiver_reason` (запись в `waiver`) — иначе `E_EVIDENCE`
  (подсказка: либо выполнить, либо явно отказаться с обоснованием).
- Идемпотентность: повторный вызов с теми же аргументами при уже применённом результате → текущий снимок без
  новой ревизии (`applied: false`).

## 7. `checklist_finalize` — гейт и отчёт

### Вход
| Аргумент | Тип | Обяз. |
|----------|-----|-------|
| `checklist_id` | `str \| None` | нет |
| `summary` | `str \| None` (≤ 4000) | нет — итоговый текст для отчёта |
| `allow_failed` | `bool` (по умолч. `false`) | нет — завершить как `completed` при `failed`-задачах (обязательные `failed` трактуются как waiver с указанием в отчёте) |

### Выход (успех)
```json
{
  "checklist_id": "cl_…", "status": "completed", "revision": 23,
  "completed_at": "2026-12-01T12:00:00Z",
  "report_markdown": "# Checklist report: …",
  "report_path": "<data_dir>/projects/<key>/checklists/<id>/report.md",
  "state_path": "<data_dir>/projects/<key>/checklists/<id>/state.json",
  "summary": {"completed": 10, "skipped_with_waiver": 1, "failed": 0},
  "report_hash": "sha256:…"
}
```

### Ошибка гейта
`ToolError("E_FINALIZE: checklist is not complete. 2 blocking tasks: T-007 (blocked), T-009 (pending). Hint: …")`,
а также structured детализация в тексте (блокирующие задачи, причины).

Проверки гейта (все обязательны):
1. чек-лист `active` (не `draft`)/не `abandoned`;
2. нет задач `in_progress`;
3. каждая `required` задача: `completed` ИЛИ (`skipped` с waiver) ИЛИ (`failed` + `allow_failed=true`);
4. нет `required` задачи в `pending`/`blocked`/`failed` (последнее — если `allow_failed=false`);
5. у каждой `completed` — непустые `method` и `evidence`;
6. все `depends_on` существующих задач разрешены.

## 8. `checklist_export` — экспорт

**Annotations:** `readOnlyHint=true, idempotentHint=true`.

### Вход
| Аргумент | Тип | Обяз. |
|----------|-----|-------|
| `format` | `Literal["json","markdown","jsonl"]` | да |
| `checklist_id` | `str \| None` | нет |
| `include_events` | `bool` (по умолч. `true`) | нет |

### Выход
```json
{"format": "json", "export_schema": "checklist-llm/export/1", "content": "…",
 "bytes": 12345, "sha256": "…", "path": "<…>/state.json"}
```
`markdown` возвращает отчёт (как `finalize`, но без изменения статуса); `jsonl` — события по строкам.
Ограничение ответа 256 КБ: при превышении — `content` пуст, `truncated:true`, файл записан по `path`.

---

## 9. Ресурсы

| URI | MIME | Описание | Annotations |
|-----|------|----------|-------------|
| `checklist://policies/agent-policy` | `text/markdown` | Полная политика работы агента: цикл, статусы, доказательства, что делать при ошибках, примеры 8 инструментов | audience `assistant`, priority 1.0 |
| `checklist://{checklist_id}/report` | `text/markdown` | Отчёт активного/завершённого чек-листа (рендер по требованию) | audience `assistant`+`user`, priority 0.8 |
| `checklist://{checklist_id}/state` | `application/json` | Полный машиночитаемый снимок | audience `assistant` |

Неизвестный id/uri → `ResourceError` (FastMCP отдаёт ошибку чтения — E1).

## 10. `instructions` (фрагмент, утверждённый текст — `domain/policy.py`)

```
Checklist LLM MCP keeps a persistent, verifiable task checklist. Use it for any multi-step task.
Workflow: checklist_llm(action="init", goal, plan) -> loop { checklist_next -> do work ->
checklist_update(task_id, status="in_progress", method) after starting -> checklist_complete(
task_id, status="completed", method, result, evidence=[...]) } -> checklist_finalize.
Never claim success without checklist_finalize returning status="completed". Evidence must be real
(file paths, command output, URLs); methods describe actions taken, not intentions.
Full policy: read resource checklist://policies/agent-policy.
```
(первый абзац ≤ 512 символов — проверяется тестом)

## 11. Совместимость и контрактные тесты

| Проверка | Тест |
|----------|------|
| Ровно 8 инструментов; имена, `readOnlyHint`, наличие `outputSchema` | `tests/contract/test_tool_list.py` |
| Схемы идентичны golden-файлам (снапшот) | `tests/contract/snapshots/*.json` |
| Нет `$ref`, нет `oneOf/anyOf` на корне | `tests/contract/test_schema_shape.py` |
| `structuredContent` равен JSON в `content[0].text` | `tests/contract/test_structured.py` |
| Ошибки `E_*` приходят как `isError` с кодом | `tests/contract/test_errors.py` |
| `instructions` ≤ 512 в первом абзаце | `tests/contract/test_instructions.py` |
| Схемы суммарно ≤ бюджет NFR-05 | `tests/contract/test_budget.py` |

При изменении контракта: обновить этот документ, golden-снапшоты, `CHANGELOG.md` и увеличить `mcp-api`
версию.
