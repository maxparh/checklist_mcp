# MCP API — контракт инструментов и ресурсов

## 0. Соглашения

Восемь инструментов; один проект задаётся оператором. `project`, `profile`, `client_ref`,
`waiver_reason`, `allow_failed` и `keep_ids` не принимаются. Все мутации требуют
`request_id` (UUID) и `expect_revision` (целое ≥0); цель мутации чек-листа всегда
явный `checklist_id` (UUID). Для `init` и `import` используется `project_revision`.
После потери ответа повторить исходный запрос без поправок; после `E_CONFLICT`
прочитать актуальное состояние перед новым запросом. См. [модель](DATA_MODEL.md).

Вход — JSON object; неизвестное поле и явный `null` запрещены. Отсутствие означает
default только там, где он указан. Все строки, кроме описания и вложенного сериализованного
снимка, после trim непустые. UUID lowercase с дефисами, ID задачи `T-[0-9]{3,19}` в
канонической форме. Условные допустимые поля — по ветвям ниже. Машиночитаемые схемы:
[контракт](mcp-tools.schema.json); значения и связи поверх схем валидирует сервис.
JSON-RPC ошибки протокола отдельно от `isError:true` для вызова инструмента; текст
tool-ошибки — JSON `{code,message,details}` (все поля обязательны, `details` — объект,
пустой при отсутствии разрешённых подробностей). Коды: `E_INPUT` (форма), `E_STATE`,
`E_DEPENDENCY`, `E_EVIDENCE`, `E_FINALIZE`, `E_NOT_FOUND`, `E_IDEMPOTENCY`, `E_CONFLICT`,
`E_SCHEMA`, `E_LIMIT`, `E_BUSY`, `E_STORAGE`. Валидатор адаптера обязан отображать
отклонённые аргументы в `E_INPUT`, не выбрасывая внутренние исключения наружу.
`E_CONFLICT` содержит актуальную `revision`; `E_FINALIZE` — первые 10 `blocking`
(ID и статус) и `total`; нет отражения произвольного текста и секретов в ошибках.

Стандартный успех — `structuredContent` и короткий текст-указатель; для ревизии без
`structuredContent` единственный text content содержит тот же JSON без дополнительных
полей. `state` — `{checklist_id,revision,status,counts}`
со счётчиками шести статусов. Ответы `next`/мутаций ограничены 4/6 KiB UTF-8;
`get` ≤64 KiB, inline export содержит до 256 KiB содержимого (ограничение на JSON
обёртку 2 MiB). Лимит тела HTTP 2 MiB до разбора. Измерять каноническую полезную
нагрузку и отдельно фактический wire-ответ. Поля стабильны во всех harness.

`PlanTask`: `ref` (ASCII `[a-z][a-z0-9_-]{0,39}`), `title` (≤120), `description`
(≤1000, default `""`), `required` (default true), `priority` (default `medium`),
`acceptance_criteria` (1–5 строк по ≤240), `depends_on` (≤20, default `[]`).
Ссылки `ref` действуют только в данном запросе; канонические `T-…` — существующие
задачи того же чек-листа. Дубликаты и циклы запрещены. Длина строк — в Unicode
code points; списки задач в одном `add` — 1–25, максимум в чек-листе — 200.

В таблицах ниже `W` — обязательные `request_id,expect_revision`, `C` — обязательный
`checklist_id`. Аннотации инструментов: `get`, `next`, `export` read-only; `llm`
destructive (содержит reset/replan), `update` и `complete` conservative destructive,
`add` и `finalize` non-destructive; `openWorldHint:false`, `idempotentHint:true`
для мутаций в пределах указанного повтора.

## 1. `checklist_llm`

| `action` | Другие поля | Результат |
|---|---|---|
| `resume` | `checklist_id?`, `after_id?` (только без `checklist_id`) | `{project_id,project_revision,found,state?,items,next_after_id?}` |
| `init` | W, `goal` (≤1000), `plan` (1–200), `start?=true` | `{state}` |
| `activate` | W, C | `{state}` |
| `replan` | W, C, `remove` (≤200 ID), `tasks` (≤25 PlanTask), `reason` (≤1000) | `{state,added}` |
| `reset` | W, C, `reason` (≤1000) | `{state}` |
| `import` | W, `payload` (строка со снимком) | `{state}` |

`resume` без ID читает указатель открытого чек-листа; `items` — до 20 элементов
`{checklist_id,status,revision}`, упорядоченных по UUID, для поиска закрытых и открытых.
`found` сообщает о выбранном чек-листе; явный неизвестный ID — `E_NOT_FOUND`, при
явном известном ID `items=[]`. Курсор
`after_id` исключительный; если между страницами изменилась `project_revision`, начать
перечисление заново. `init` с другим открытым чек-листом — `E_CONFLICT`. `replan` сохраняет
неуказанные задачи, требует непустой эффект и применяет [гейт модели](DATA_MODEL.md#3-жизненный-цикл-чек-листа).
`added` — отображение `ref → task_id`, включая для `add`. `import` сохраняет ID.

## 2. `checklist_get`

Вход: C; либо `task_id` для полного объекта задачи, либо `view?=tasks` (`tasks|events`)
и `after?=0` (позиция или номер события). Результат `{state,task?,items?,next_after?}`.
Страница до 10 элементов и до 64 KiB; список задач содержит `{id,position,title,status,required}`,
события — `{seq,kind,at,state_hash}`. Продолжение только при той же `revision`, иначе
перечитать с начала. Полный объект задачи — строка `tasks` снимка (см. модель §7).
Полную дельту событий выдаёт `export`.

## 3. `checklist_next`

Вход: C, `max_tasks?=3` (1–10). Выход `{state,mode,tasks,done,next_hint}`:
`mode=draft|working|ready|blocked|done|completed|abandoned`. `tasks`: до `max_tasks`
элементов `{id,title,status,required,reason?,dependency_id?}`. `reason` — краткий код
`blocked|dependency|retry`; `dependency_id` — первый неудовлетворённый непосредственный
предок по позиции. `done` истинен только при открытом гейте по модели.
Кандидатов, не поместившихся в бюджет, не включают; детали читать через `get`.

## 4. `checklist_add`

Вход: W, C, `tasks` (1–25), `after?` (существующий ID, иначе добавить в конец).
Выход `{state,added}`. Одна транзакция, одна квитанция, одна ревизия. Разрешено в
`draft|active`; ссылки проверяются на результирующем DAG.

## 5. `checklist_update`

Вход: W, C, `task_id`, `action=start|block|reopen`. Для `start` обязательно `method`
(≤1000); для `block|reopen` обязательно `reason` (≤1000). Остальные поля запрещены.
Выход `{state,task_id,task_status}`. См. матрицу [переходов](DATA_MODEL.md#42-матрица-переходов).

## 6. `checklist_complete`

Вход: W, C, `task_id`, `outcome=completed|failed|skipped`. `completed`: `result` (≤2000)
и `evidence` (1–10 строк по ≤400); `failed`: `result` (≤2000); `skipped`: `reason`
(≤1000). Остальные поля запрещены. Выход `{state,task_id,task_status}`.

## 7. `checklist_finalize`

Вход: W, C, `summary?` (≤2000, при отсутствии — SQL `NULL`). Выход `{state,report_hash,closed_at}`. В транзакции
проверяются ревизия и гейт; сохраняются метаданные финала, хэш отчёта, событие и
квитанция. При отказе нет побочных эффектов. Отчёт читается через ресурс или экспорт.

## 8. `checklist_export`

Вход: C, `format=json|markdown|jsonl`. Выход `{checklist_id,revision,format,content,sha256}`.
`json` — канонический переносимый снимок, `jsonl` — канонические события по одному
на строку с LF, `markdown` — отчёт. `sha256` вычисляется по UTF-8 `content`.
При >256 KiB — `E_LIMIT` с указанием CLI. MCP не пишет файлы, не называет пути сервера
и не фиксирует событие экспорта. Перенос больших снимков:

```text
checklist-llm-mcp export --checklist-id <uuid> --format json --output <file>
checklist-llm-mcp import --input <file> --request-id <uuid> --expect-revision <n>
```

Оператор переносит файл между компьютерами; CLI использует тот же сервис, тот же
формат и отдельный лимит CLI. Для нового проекта стартовая ревизия 0.
Чтобы сохранить идентичность проекта при переносе между независимыми базами,
укажите одинаковый `--project-id` и разные `--data-dir` перед подкомандами.
CLI ограничивает снимок 16 MiB, не перезаписывает существующий выходной файл
и выводит в stdout только метаданные результата. Повтор с тем же `--request-id`
и теми же аргументами возвращает сохранённую квитанцию.

## 9. Ресурсы

`checklist://policies/agent-policy` — статические правила; `checklist://{checklist_id}/report`
— Markdown выбранной ревизии в настроенном проекте, лимит 256 KiB.

## 10. Инструкции

Составь план со строгими критериями. Прочитай задачу, запиши `start` перед внешней
работой, после неё сохрани результат и доказательства. При `E_CONFLICT` перечитай
состояние. Вызови `finalize`, когда все обязательства выполнены. Подсказки и ресурсы
не гарантируют следование модели и не подтверждают качество её доказательств.

## 11. Примеры и проверка

[Примеры всех восьми запросов](review/MCP_EXAMPLES.json). Developer сверяет
`tools/list`, JSON Schema и результаты `tools/call` на закреплённых версиях SDK.
Файл схемы проверяет тройку `{tool,input,output}`; для `inputSchema` и `outputSchema`
публикуются соответствующие под-схемы с локальными `$defs` (общий конверт в MCP не передаётся).
