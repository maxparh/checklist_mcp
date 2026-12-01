# Эксперимент SQL DDL

Команда из корня: `python -B docs/review/probe_batch_ddl.py`. Скрипт исполняет опубликованный
DDL, без сервера и зависимостей. Нормализация запроса и хэши событий в эксперименте —
тестовые данные; проверяются транзакции и ограничения SQLite.

До исправления на той же платформе: первая строка вставлена, вторая —
`SQLITE_CONSTRAINT_UNIQUE: UNIQUE constraint failed: task.checklist_id, task.client_ref`.
Ключ batch ошибочно уникализировался на каждой задаче. В редакции 02 ключ расположен
в `receipt`, один раз на всю операцию.

```text
Python 3.14.10, SQLite 3.50.4: DDL OK
workflow, initial task and open pointer OK
two-task batch and exact replay at stale revision OK
E_IDEMPOTENCY: rollback, unchanged database
E_CONFLICT: rollback, unchanged database
SQLITE_CONSTRAINT_UNIQUE: rollback, unchanged database
SQLITE_CONSTRAINT_PRIMARYKEY: rollback, unchanged database
retry after rollback OK; tasks=5 receipts=2 events=3; foreign_key_check=[]; integrity_check=ok
```
