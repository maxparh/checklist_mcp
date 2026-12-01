# Диагностика локального проекта

```shell
checklist-llm-mcp --project-id <uuid> --data-dir <private-directory> doctor
```

Команда печатает JSON с версиями приложения, Python и зависимостей, путём
базы, версией схемы, итогом `integrity_check` и списком `projection_stale`.
`write_permissions` проверяет доступность записи по правам ОС без пробной
записи в базу. Код выхода `1` сообщает о проблеме; код `0` — успешная проверка.
Отсутствующую базу команда не создаёт.

Чтобы опубликовать отсутствующую проекцию текущей ревизии:

```shell
checklist-llm-mcp --project-id <uuid> --data-dir <private-directory> project --checklist-id <checklist-uuid>
```

Если каталог нужной ревизии существует, но повреждён, переместите его в
резервный каталог, затем повторите `project`. `doctor` не удаляет файлы
и не восстанавливает повреждённую SQLite-базу.
