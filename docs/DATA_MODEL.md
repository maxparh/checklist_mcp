# Модель данных Checklist LLM MCP

## 1. Границы и идентификаторы

Одна БД на проект, доступный через один настроенный экземпляр сервера. Оператор задаёт
канонический UUID проекта (`project_id`, lowercase UUID); каталог `projects/<project_id>/`
в приватном `data_dir`. Имя каталогов рабочей копии не участвует в выборе. БД хранит UUID
в `project_state`; несовпадение с конфигурацией — отказ запуска. Два harness продолжают
работу при одинаковых `data_dir` и `project_id`. UUID чек-листа глобальный, `T-001` —
локальный ID задачи (десятичный счётчик с минимум тремя разрядами). `next_task_seq`
начинается с 1, обозначает первый ещё не выданный номер и не уменьшается при удалении.

## 2. Поля задач

`position` задаёт полный порядок, `priority`: `low|medium|high|critical`. `title`,
`description`, `acceptance_criteria`, `depends_on`, `required` описывают работу. Их нельзя
менять для существующей задачи: иначе можно подменить обязательство. `method`, `result`,
`evidence`, `reason`, временные метки описывают последнее выполнение. История сохраняет
предыдущие попытки. Граф — DAG внутри чек-листа, без повторных рёбер и ссылок на удалённые
задачи; сервер проверяет итоговый граф целиком.

## 3. Жизненный цикл чек-листа

`init` создаёт `draft` или `active` с непустым планом и хотя бы одной обязательной задачей.
`activate` переводит `draft → active`; `reset` переводит `draft|active → abandoned` с причиной.
`completed` и `abandoned` неизменяемы. На проект допускается один `draft|active`;
указатель `open_checklist_id` изменяется в той же транзакции. При `finalize` и `reset` указатель
очищается. Импорт открытого чек-листа подчиняется этому же ограничению. При открытии БД
указатель сверяется с единственной открытой строкой; нарушение — `E_STORAGE`, без догадок.

Гейт успеха: чек-лист `active`, **все** обязательные задачи `completed`, все необязательные
в `completed|failed|skipped`. Гейт, результат `next.done`, отчёт и тесты используют один
предикат. `replan` в `draft|active` удаляет только явно перечисленные необязательные `pending`, без входящих
рёбер от сохраняемых задач. Он добавляет новые задачи и не меняет обязательства существующих;
если существует `in_progress`, вся операция отклоняется. `reset` не является успехом.

## 4. Задачи

### 4.1 Поля и доказательства

Строки, обязательные по переходу, после trim непустые. `start` фиксирует `method` и время
до внешней работы. `completed` требует `method`, `result` и хотя бы одну строку `evidence`;
`failed` требует `method` и `result`. Обе операции используют `method` текущей попытки.
Evidence при `completed` — полный список, без append. `block` и `skipped` требуют `reason`.
Попытка начинается заново с пустыми результатом и evidence; прошедшая попытка остаётся в событиях.

### 4.2 Матрица переходов

| Исходное | Вызов | Конечное | Условие |
|---|---|---|---|
| `pending` | `update(start)` | `in_progress` | все зависимости `completed`; нет другой `in_progress` |
| `pending`, `in_progress` | `update(block)` | `blocked` | причина; при работе закрывает попытку |
| `blocked`, `failed`, `completed`, `skipped` | `update(reopen)` | `pending` | причина; ни один транзитивный потомок не `in_progress`/`completed`/`failed` |
| `in_progress` | `complete(completed\|failed)` | выбранный исход | зависимости `completed`, поля §4.1 |
| `pending`, `blocked`, `in_progress` | `complete(skipped)` | `skipped` | только необязательная задача; причина |

Все остальные переходы запрещены. Переходы разрешены только в `active`. Зависимость
удовлетворена исключительно статусом `completed`: пропущенный необязательный предок сам по
себе не освобождает потомка. Для продолжения предок должен быть переоткрыт и завершён.
`reopen` очищает оперативные поля попытки; блокировка из `pending` не создаёт время старта.
`finished_at` фиксируется при исходе `completed|failed|skipped` или блокировке начатой попытки.

### 4.3 Планировщик

Читает согласованный снимок, не меняет статус. Для `draft` возвращает `draft` и подсказку
`activate`; закрытому чек-листу — его статус. При рабочей задаче возвращает только её как
`working`; иначе `ready` — `pending` с полностью закрытыми зависимостями, сортировка по
убыванию приоритета, затем по `position`. Если гейт открыт — `done`, в остальных случаях
без готовых задач — `blocked`: прямой блок, неоконченный предок (с ID) или `failed` с
подсказкой для `reopen`. Полный перечень выводится страницами через `get`.

## 5. События и ревизии

Одна успешная мутация — одна ревизия и одно событие с `seq = revision`, начиная с 1;
в событии вид операции, UTC, нормализованная дельта (включая старые значения при замене
или удалении) и хэш состояния после дельты. Ни секретов конфигурации, ни произвольной
идентичности клиента в событиях. Импорт восстанавливает историю без новой ревизии; сам
импорт учитывается в проектном журнале запросов. `project_revision` увеличивается при
создании, импорте и закрытии чек-листа (изменение набора/указателя); проектные чтения
возвращают эту ревизию. Для финала сохраняются summary, UTC, версия рендера и хэш Markdown.

## 6. Повтор и атомарность

В `BEGIN IMMEDIATE` сначала поиск квитанции по `(scope, tool, request_id)`; scope —
`project` для init/import, иначе UUID чек-листа. Для существующей квитанции тот же хэш
нормализованного тела возвращает первоначальный ответ, включая прежнюю ревизию; другой
хэш — `E_IDEMPOTENCY`. Затем проверка обязательной `expect_revision` (проектной для
init/import, иначе чек-листа); несовпадение — `E_CONFLICT`. Хэш покрывает действие,
цель, полезную нагрузку с раскрытыми defaults и `expect_revision`, исключает `request_id`.
Любая ошибка откатывает всю операцию; отказ не сохраняется. Квитанция и её полный
структурированный ответ записываются вместе с данными, событием и новым указателем.
Квитанции не очищаются автоматически. Новая финализация закрытого чек-листа отклоняется
как изменение терминального состояния; точный повтор возвращает прежний результат.
MVP: один внешний исполнитель на открытый чек-лист, атомарный переход `start`;
`working` не является разрешением второму исполнителю начать работу. Потеря исполнителя
требует ручного согласования перед продолжением.

## 7. Переносимый снимок `checklist/snapshot/1`

JSON-объект ровно с полями `schema`, `checklist`, `tasks`, `events`, `receipts`, `checksum`.
`checklist` несёт все столбцы таблицы; `tasks` — все столбцы без `checklist_id`,
`events` — без `checklist_id`, `receipts` — только квитанции scope этого чек-листа
без поля `scope`. Суффикс `_json` в DDL означает разобранное JSON-значение под тем же
именем в снимке. Все nullable поля присутствуют с `null`; `required` — JSON boolean.
Задачи упорядочены по `(position,id)`, события по `seq`, квитанции по `(tool,request_id)`.
Локальные пути хранения, `project_id`, указатель, проектная ревизия и проектные квитанции
не переносятся. Цель переноса — точное равенство перечисленных данных и байтов финального
отчёта, включая `next_task_seq`, историю, хэши, ID и временные метки.

Канонизация: UTF-8 без BOM, Python `json.dumps(sort_keys=True, ensure_ascii=False,
separators=(',', ':'), allow_nan=False)`; допустимы только целые числа (в пределах
signed 64-bit), строки без непарных суррогатов, bool, null, объекты и массивы; дубли
ключей отклоняются. `checksum` — lowercase SHA-256 канонического объекта без `checksum`;
`state_hash` — SHA-256 канонического `{"checklist":…, "tasks":…}` после соответствующей
мутации. `report_hash` — SHA-256 отчёта, который не содержит собственного хэша или
хэша снимка. `delta_json` для init — состояние целиком; для следующих событий — массив
изменений `{entity, id, before, after}` (`entity=checklist|task`, `null` при создании/удалении,
значения — полные строки снимка). Проверка воспроизводит переходы и хэши от genesis.

До импорта: лимит байтов, строгий разбор, версия, checksum, типы/лимиты API, равенство
восстановленного из событий состояния, непрерывные `seq/revision`, инварианты DAG,
времён, терминальных статусов, счётчика, квитанций и воспроизводимость хэша отчёта.
Квитанция должна ссылаться на существующую ревизию и содержать валидный ответ своего tool.
Импорт сохраняет ID, не сливает и не переписывает данные. В одной транзакции повторно
проверяются коллизии UUID и отсутствие другого открытого чек-листа, затем вставляются
все строки и новая проектная квитанция. Любая коллизия новой операции — `E_CONFLICT`.
Checksum проверяет целостность, не подлинность: импортировать только доверенные снимки.
Пределы: 256 KiB для MCP JSON-снимка (UTF-8 перед разбором), 16 MiB для CLI; 200 задач,
10 000 событий и 10 000 квитанций на снимок. Новый запрос, превышающий переносимые
пределы CLI, отклоняется без изменения состояния. Для `draft|active` оставить резерв
64 KiB, одну запись истории и одну квитанцию для `finalize` либо `reset`; тот же
резерв проверять при импорте. Сообщение `E_LIMIT` указывает на исчерпание бюджета;
оператор может экспортировать текущий снимок и закрыть чек-лист без успеха через `reset`.

## 8. SQL DDL (v1)

```sql
PRAGMA journal_mode = WAL;
PRAGMA synchronous = FULL;
PRAGMA foreign_keys = ON;

CREATE TABLE checklist (
    id TEXT NOT NULL PRIMARY KEY,
    goal TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('draft','active','completed','abandoned')),
    revision INTEGER NOT NULL CHECK (revision >= 1),
    next_task_seq INTEGER NOT NULL CHECK (next_task_seq >= 1),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    activated_at TEXT,
    closed_at TEXT,
    close_reason TEXT,
    summary TEXT,
    render_version INTEGER,
    report_hash TEXT,
    CHECK (status <> 'completed' OR
           (closed_at IS NOT NULL AND render_version IS NOT NULL AND report_hash IS NOT NULL))
);
CREATE UNIQUE INDEX one_open_checklist ON checklist((1))
    WHERE status IN ('draft','active');

CREATE TABLE project_state (
    singleton INTEGER NOT NULL PRIMARY KEY CHECK (singleton = 1),
    project_id TEXT NOT NULL UNIQUE,
    project_revision INTEGER NOT NULL CHECK (project_revision >= 0),
    open_checklist_id TEXT REFERENCES checklist(id)
);

CREATE TABLE task (
    checklist_id TEXT NOT NULL REFERENCES checklist(id),
    id TEXT NOT NULL,
    position INTEGER NOT NULL CHECK (position >= 1),
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('pending','in_progress','blocked','completed','failed','skipped')),
    priority TEXT NOT NULL CHECK (priority IN ('low','medium','high','critical')),
    required INTEGER NOT NULL CHECK (required IN (0,1)),
    acceptance_json TEXT NOT NULL,
    depends_json TEXT NOT NULL,
    method TEXT,
    result TEXT,
    evidence_json TEXT NOT NULL DEFAULT '[]',
    reason TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT,
    PRIMARY KEY (checklist_id, id),
    UNIQUE (checklist_id, position),
    CHECK (required = 0 OR status <> 'skipped')
);
CREATE UNIQUE INDEX one_in_progress ON task(checklist_id) WHERE status = 'in_progress';

CREATE TABLE event (
    checklist_id TEXT NOT NULL REFERENCES checklist(id),
    seq INTEGER NOT NULL CHECK (seq >= 1),
    kind TEXT NOT NULL,
    at TEXT NOT NULL,
    delta_json TEXT NOT NULL,
    state_hash TEXT NOT NULL,
    PRIMARY KEY (checklist_id, seq)
);

CREATE TABLE receipt (
    scope TEXT NOT NULL CHECK (scope = 'project' OR length(scope) = 36),
    tool TEXT NOT NULL,
    request_id TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    response_json TEXT NOT NULL,
    PRIMARY KEY (scope, tool, request_id)
);

PRAGMA user_version = 1;
```

## 9. Инварианты и миграции

DDL защищает ключи, порядок, принадлежность, единственную открытую работу и запрет
пропуска обязательной задачи. Сервис в той же транзакции проверяет DAG, переходы,
согласованность указателя, квитанций, счётчика, ревизий и финальный гейт. При смене порядка
перенумерация выполняется в два этапа через временные свободные положительные позиции.
`foreign_keys`, `synchronous=FULL` и `busy_timeout=5000` на каждом соединении; WAL
только на локальном диске. Миграция под блокировкой записи, `user_version` меняется
атомарно; неизвестная будущая или повреждённая БД отклоняется без пересоздания.
