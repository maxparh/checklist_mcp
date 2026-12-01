# Checklist LLM MCP — экспериментальный MVP

Локальный FastMCP-сервер для ведения чек-листа агента. Он хранит план, статусы,
доказательства и историю в SQLite и отклоняет финализацию, пока остались
незакрытые обязательства. После перезапуска можно продолжить с той же ревизии.

## Установка и запуск

Из корня репозитория, Python 3.12+:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\python.exe -m checklist_llm_mcp --project-id 00000000-0000-4000-8000-000000000001
```

На Linux/macOS используйте `.venv/bin/python`. Установленная команда
`checklist-llm-mcp` эквивалентна `python -m checklist_llm_mcp`. Процесс ожидает
MCP-сообщения на stdin.

Оператор выбирает UUID проекта один раз (например, `python -c "from uuid import uuid4; print(uuid4())"`).
SQLite находится в `projects/<UUID>/checklist.sqlite3` внутри пользовательского
каталога приложения. Его можно переопределить флагом `--data-dir` или переменной
`CHECKLIST_DATA_DIR`. Используйте приватный локальный каталог; в Windows
доступ к нему ограничивает владелец настройкой ACL. Для продолжения из другого
клиента укажите тот же UUID и каталог.

## Подключение

- **Codex:** перенесите [`examples/codex.toml`](examples/codex.toml) в
  `~/.codex/config.toml` или в `.codex/config.toml` доверенного проекта.
- **OpenCode V2:** добавьте запись из [`examples/opencode.json`](examples/opencode.json)
  в проектный `opencode.json(c)` под `mcp.servers`. Статус можно проверить
  через `opencode mcp list`. В локальной проверке OpenCode 2.4.3 не увидел
  запись; подключение подтверждено на Codex.

В обоих файлах замените путь к Python на абсолютный путь к окружению с
установленным пакетом и укажите свой UUID. Если нужен отдельный каталог
данных, добавьте `--data-dir` и абсолютный путь к аргументам команды.

## Инструменты

| Инструмент | Назначение |
|---|---|
| `checklist_llm` | `resume`, `init`, `activate`, `reset` (отказ от чек-листа) |
| `checklist_get` | Список задач или событий; детали отдельной задачи |
| `checklist_next` | Текущая задача, готовые задачи или причины остановки |
| `checklist_add` | Атомарное добавление пакета задач |
| `checklist_update` | `start`, `block`, `reopen` |
| `checklist_complete` | `completed`, `failed`, `skipped` |
| `checklist_finalize` | Проверка строгого гейта и закрытие |
| `checklist_export` | Чтение отчёта Markdown, снимка JSON или событий JSONL |

Обычный цикл: `resume` → `init` с планом → `next`/`get` → `update(start)` с
методом → выполнение внешней работы → `complete` с результатом и доказательствами
→ `finalize`. Для `init` передавайте ревизию проекта, для остальных мутаций —
ID и ревизию чек-листа. Для каждой новой мутации нужен новый `request_id`.
После потери ответа повторите исходный запрос без изменений.
См. [контракт MCP](docs/MCP_API.md) и [примеры аргументов](docs/review/MCP_EXAMPLES.json).

## Проверки и ограничения

Установите `.[dev]` вместо `.` и запустите `python -m pytest -q` из этого же
окружения. Сценарий запускает настоящий stdio-процесс в двух режимах MCP.
Результаты, известные ограничения и список файлов — в
[отчёте разработчика](.handoff/reports/02-developer.md).
