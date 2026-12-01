# Модель данных Checklist LLM MCP

- Версия: 1.0 (этап Architect)
- Дата: 2026-12-01
- Связанные: [ARCHITECTURE §7](ARCHITECTURE.md), [MCP_API](MCP_API.md), [ADR-004](adr/ADR-004-storage-sqlite.md),
  [ADR-006](adr/ADR-006-concurrency.md)

Источник достоверности — SQLite. Модели описаны Pydantic (runtime) и SQL (storage). JSON-представления —
экспорт/импорт и MCP structured content.

---

## 1. ER-диаграмма

```mermaid
erDiagram
    CHECKLIST ||--o{ TASK : contains
    CHECKLIST ||--o{ EVENT : records
    CHECKLIST ||--o| WAIVER : may_have

    CHECKLIST {
        text id PK
        text project_key
        text goal
        text status
        text close_reason
        int revision
        int schema_version
        text created_at
        text updated_at
        text activated_at
        text completed_at
        text report_hash
        text export_hash
    }
    TASK {
        text checklist_id PK
        text id PK
        int position
        text title
        text description
        text status
        text priority
        int required
        text acceptance_json
        text depends_json
        text method
        text result
        text evidence_json
        text blocked_reason
        text waived_reason
        text client_ref
        text created_at
        text updated_at
        text started_at
        text finished_at
    }
    EVENT {
        int seq PK
        text checklist_id
        int revision
        text kind
        text task_id
        text actor
        text at
        text payload_json
        text state_hash
    }
    WAIVER {
        text checklist_id PK
        text task_id PK
        text reason
        text granted_by
        text granted_at
    }
```

`WAIVER` материализует отказ от обязательной задачи и делает его явным в отчёте/экспорте (не теряется в
свободном тексте).

## 2. Перечисления

```python
class TaskStatus(StrEnum):
    PENDING = "pending"; IN_PROGRESS = "in_progress"; BLOCKED = "blocked"
    COMPLETED = "completed"; FAILED = "failed"; SKIPPED = "skipped"

class TaskPriority(StrEnum):
    LOW = "low"; MEDIUM = "medium"; HIGH = "high"; CRITICAL = "critical"

class ChecklistStatus(StrEnum):
    DRAFT = "draft"; ACTIVE = "active"; COMPLETED = "completed"; ABANDONED = "abandoned"
```

Порядок приоритета для выбора следующей задачи: `critical > high > medium > low` (для стабильности — затем
`position`).

## 3. Жизненный цикл чек-листа (правила)

| Переход | Инициатор | Условие |
|---------|-----------|---------|
| `∅ → draft` | `checklist_llm(init)` | цель непустая; план непустой; граф валиден; ID уникальны |
| `draft → active` | первый `next`/`add`/`update`/`complete` или `init(start=true)` | — |
| `active → active` | мутации | допустимые переходы задач |
| `active → completed` | `finalize` | нет `in_progress`; все `required` в `completed` или `skipped`+waiver; нет `blocked`/`failed` среди required |
| `active → abandoned` | `checklist_llm(reset)` | явное действие пользователя/агента |
| `completed → *` | запрещено | `E_STATE` (кроме `export`) |

`finalize` идемпотентен: на `completed` возвращается тот же отчёт, ревизия не меняется.

## 4. Задачи

### 4.1 Поля и правила

| Поле | Тип | Обяз. | Правило |
|------|-----|-------|---------|
| `id` | `T-\d{3,}` | да | уникален в чек-листе; не переиспользуется (next_counter) |
| `title` | str ≤ 200 | да | непустой после trim |
| `description` | str ≤ 4 000 | нет | по умолчанию = title |
| `acceptance_criteria` | list[str 1..500] | да | ≥ 1 элемент, непустые |
| `status` | TaskStatus | да | по умолчанию `pending` |
| `priority` | TaskPriority | нет | `medium` по умолчанию |
| `required` | bool | нет | `true` по умолчанию |
| `depends_on` | list[task_id] | нет | ссылки только на существующие; без циклов; без самоссылки |
| `method` | str ≤ 8 000 | при `in_progress/blocked/completed/failed/skipped` | факт действий |
| `result` | str ≤ 8 000 | при `completed/failed` | наблюдаемый результат |
| `evidence` | list[str 1..2 000] ≤ 50 | при `completed` | ≥ 1 элемент |
| `blocked_reason` | str ≤ 2 000 | при `blocked` | причина и что нужно для разблокировки |
| `waived_reason` | str ≤ 2 000 | при `skipped` для `required` | запись в `WAIVER` |
| `timestamps` | UTC ISO-8601 | — | `created_at`, `updated_at`, `started_at`, `finished_at` |

### 4.2 Матрица допустимых переходов статусов

| Из \ В | pending | in_progress | blocked | completed | failed | skipped |
|--------|:-------:|:-----------:|:-------:|:---------:|:------:|:-------:|
| **pending** | — | ✔ (method) | ✔ (reason) | ✘ `E_STATE` | ✘ | ✔ (waiver*) |
| **in_progress** | ✔ (отмена) | ✔ (idempotent) | ✔ (reason) | ✔ (method+result+evidence) | ✔ (method+result) | ✔ (waiver*) |
| **blocked** | ✔ | ✔ | ✔ (обновить причину) | ✔ | ✔ (result) | ✔ (waiver*) |
| **completed** | ✔ (reopen) | ✘ | ✘ | ✔ (idempotent) | ✘ | ✘ |
| **failed** | ✔ (reset) | ✔ (re-open) | ✔ | ✔ (после исправления) | ✔ | ✔ (waiver*) |
| **skipped** | ✔ (unskip) | ✔ | ✘ | ✘ | ✘ | ✔ |

\* Для `required=true` waiver обязателен; `waiver_reason` пишется в таблицу `waiver`. Для `required=false`
waiver не требуется.

Дополнительные правила:
- Переход в `in_progress`/`completed`/`failed` требует, чтобы **все зависимости** были `completed` или
  `skipped+waiver`; иначе `E_DEPENDENCY` со списком незакрытых id.
- `completed` и `failed` запрещены в чек-листе `completed`.
- Изменение `depends_on` существующей задачи разрешено только при отсутствии ссылок на неё из следующих
  задач с непереходными статусами — проще: запрещено после начала работы (нет статусов `pending` у
  зависимых/самой задачи) → `E_STATE` с подсказкой «use replan».
- `reopen` (`completed → pending`) обнуляет `finished_at` и сохраняет историю (`task.reopened`).

### 4.3 Алгоритм `checklist_next` (детерминированный)

```
ready(t)   = t.status in {pending, blocked} and all(d.status in {completed} or (d.skipped and d.waiver) for d in deps(t))
inflight   = [t for t in tasks if t.status == in_progress]
wave       = inflight or sorted([t for t in tasks if ready(t)],
                                key=lambda t: (prio_rank[t.priority], t.position))[:max_wave]   # max_wave default 3
blockers   = [t for t in tasks if t.status == blocked]
status     = "completed" if checklist.completed
             else "blocked" if not wave and any(t.status not in DONE for t in tasks if t.required)
             else "ready"   if wave
             else "done"                      # не осталось обязательных, но finalize не вызван
```

`DONE = {completed, skipped+waiver}`. Ответ `next` — снимок волны (§5 MCP_API).

## 5. События (история)

| `kind` | Когда |
|--------|-------|
| `checklist.created` | init |
| `checklist.activated` | draft→active |
| `checklist.completed` | finalize успешный |
| `checklist.reset` | reset/abandoned |
| `task.added` / `task.removed` | add / remove / replan |
| `task.updated` | изменение полей без смены статуса |
| `task.status` | любой переход статуса (с `from`/`to`) |
| `waiver.granted` | skipped required |
| `import` / `export` | операции переноса |

Каждое событие хранит `revision` (ревизия чек-листа после операции), `task_id` (если применимо),
`payload_json` и `state_hash` (SHA-256 канонического JSON состояния после операции) — для аудита и
детерминизма.

## 6. Переменные состояния (неявный контекст)

| Переменная | Где | Смысл |
|------------|-----|-------|
| `data_dir` | env `CHECKLIST_LLM_MCP_DATA_DIR` | корень данных |
| `project_key` | env `CHECKLIST_LLM_MCP_PROJECT` / cwd / аргумент | изоляция проекта |
| активный чек-лист | `<project>/ACTIVE` (id) | значение по умолчанию для `checklist_id` (E5) |
| `local_model_mode` | аргумент `checklist_llm(profile="local")` | компактные и развёрнутые подсказки для малых моделей |

## 7. Экспортная схема (JSON)

```json
{
  "export_schema": "checklist-llm/export/1",
  "exported_at": "2026-12-01T10:00:00Z",
  "project": {"key": "mcp-checklist", "data_dir_kind": "user"},
  "checklist": {
    "id": "cl_9f2c…", "goal": "…", "status": "active", "revision": 42,
    "created_at": "…", "updated_at": "…",
    "tasks": [
      {"id": "T-001", "title": "…", "description": "…", "acceptance_criteria": ["…"],
       "status": "completed", "priority": "high", "required": true, "depends_on": [],
       "method": "…", "result": "…", "evidence": ["…"], "blocked_reason": null,
       "waived_reason": null, "created_at": "…", "updated_at": "…",
       "started_at": "…", "finished_at": "…"}
    ],
    "waivers": [{"task_id": "T-009", "reason": "…", "granted_by": "agent", "granted_at": "…"}]
  },
  "events": [
    {"seq": 1, "revision": 1, "kind": "checklist.created", "task_id": null,
     "actor": "agent", "at": "…", "payload": {}, "state_hash": "…"}
  ]
}
```

Ограничения импорта: `export_schema` совместим; `checklist.id` заменяется новым или сохраняется по флагу
`keep_ids`; все проверки §4.1/§4.2 выполняются заново.

## 8. SQL DDL (v1)

```sql
PRAGMA journal_mode = WAL;
PRAGMA synchronous = FULL;
PRAGMA foreign_keys = ON;

CREATE TABLE checklist (
    id            TEXT PRIMARY KEY,
    project_key   TEXT NOT NULL,
    goal          TEXT NOT NULL,
    status        TEXT NOT NULL CHECK (status IN ('draft','active','completed','abandoned')),
    close_reason  TEXT,
    revision      INTEGER NOT NULL DEFAULT 0,
    schema_version INTEGER NOT NULL,
    next_task_seq INTEGER NOT NULL DEFAULT 0,
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL,
    activated_at  TEXT,
    completed_at  TEXT,
    report_hash   TEXT,
    export_hash   TEXT
);

CREATE TABLE task (
    checklist_id  TEXT NOT NULL REFERENCES checklist(id) ON DELETE CASCADE,
    id            TEXT NOT NULL,
    position      INTEGER NOT NULL,
    title         TEXT NOT NULL,
    description   TEXT NOT NULL,
    status        TEXT NOT NULL CHECK (status IN ('pending','in_progress','blocked','completed','failed','skipped')),
    priority      TEXT NOT NULL CHECK (priority IN ('low','medium','high','critical')),
    required      INTEGER NOT NULL CHECK (required IN (0,1)),
    acceptance_json TEXT NOT NULL,
    depends_json    TEXT NOT NULL,
    method        TEXT,
    result        TEXT,
    evidence_json TEXT NOT NULL DEFAULT '[]',
    blocked_reason TEXT,
    waived_reason TEXT,
    client_ref    TEXT,
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL,
    started_at    TEXT,
    finished_at   TEXT,
    PRIMARY KEY (checklist_id, id),
    UNIQUE (checklist_id, client_ref)
);

CREATE TABLE event (
    seq           INTEGER PRIMARY KEY AUTOINCREMENT,
    checklist_id  TEXT NOT NULL REFERENCES checklist(id) ON DELETE CASCADE,
    revision      INTEGER NOT NULL,
    kind          TEXT NOT NULL,
    task_id       TEXT,
    actor         TEXT NOT NULL,
    at            TEXT NOT NULL,
    payload_json  TEXT NOT NULL,
    state_hash    TEXT NOT NULL
);
CREATE INDEX idx_event_checklist ON event(checklist_id, seq);

CREATE TABLE waiver (
    checklist_id  TEXT NOT NULL,
    task_id       TEXT NOT NULL,
    reason        TEXT NOT NULL,
    granted_by    TEXT NOT NULL,
    granted_at    TEXT NOT NULL,
    PRIMARY KEY (checklist_id, task_id),
    FOREIGN KEY (checklist_id, task_id) REFERENCES task(checklist_id, id) ON DELETE CASCADE
);

PRAGMA user_version = 1;  -- SCHEMA_VERSION
```

## 9. Инварианты (проверяются в правилах и в тестах)

1. `revision` монотонно возрастает и совпадает с `MAX(event.revision)`.
2. `status='completed'` задачи ⇒ `method != '' and evidence != '[]'` и все зависимости закрыты.
3. `status='skipped' and required=1` ⇒ существует строка в `waiver`.
4. `depends_on` — ациклический граф, все id существуют.
5. `checklist.status='completed'` ⇒ нет `in_progress`; все required ∈ {completed, skipped+waiver};
   нет required `blocked`/`failed`.
6. `state_hash` события совпадает с SHA-256 канонического снимка после операции (проверяется `doctor`).
7. Задача `completed` не может иметь `blocked_reason`.

## 10. Версионирование и миграции

- `SCHEMA_VERSION = 1`; при открытии: `user_version == 0` → создать схему; `< SCHEMA_VERSION` → мигрировать
  последовательно; `> SCHEMA_VERSION` → `E_SCHEMA`.
- Миграции — функции `migrate_v1_to_v2(conn)` и т.д., каждая в отдельной транзакции.
- Изменение полей экспорта → новый `export_schema` + конвертер.
