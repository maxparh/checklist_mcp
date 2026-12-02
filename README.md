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
- **OpenCode V2 CLI и Desktop:** добавьте запись из
  [`examples/opencode.json`](examples/opencode.json) в `opencode.json(c)` проекта
  под `mcp.servers`. Откройте тот же проект в Desktop; статус смотрите в панели
  MCP. Для CLI выполните `opencode mcp list` из корня проекта через обычный
  общий сервис: в проверке V2.4.3 он показал `connected`, а `--standalone` —
  пустой список. Причина пока не установлена; Desktop отдельно не проверялся.

В обоих файлах замените путь к Python на абсолютный путь к окружению с
установленным пакетом и укажите свой UUID. Если нужен отдельный каталог
данных, добавьте `--data-dir` и абсолютный путь к аргументам команды.

### Ollama как локальная модель OpenCode

Запустите локальный Ollama (`ollama serve`, если приложение ещё не запущено)
и загрузите модель с поддержкой инструментов, например `ollama pull qwen3:1.7b`.
OpenCode может обнаружить её сам. Если модель не появилась, добавьте к
проектному `opencode.json(c)` раздел `providers`:

```json
{
  "providers": {
    "ollama": {
      "settings": { "baseURL": "http://127.0.0.1:11434/v1" },
      "models": { "qwen3:1.7b": { "name": "Qwen3 1.7B" } }
    }
  }
}
```

Выберите `ollama/qwen3:1.7b` в Desktop или проверьте вызов из CLI:

```powershell
opencode run --format json -m ollama/qwen3:1.7b 'Use execute to call tools.checklist.checklist_llm with action resume. Read only.'
```

Ищите завершённый `tool_use` обёртки `execute`, в выводе которого есть
ответ MCP на `resume`; обычный текст ответа сам по себе вызов не подтверждает.
В OpenCode CLI это воспроизведено по явной подсказке. Codex app-server показал восемь инструментов и
выполнил `resume` по прямому RPC. Оба прочитали один завершённый чек-лист на
ревизии 8. Полный цикл LLM и передачу незавершённой работы между агентами
предстоит испытать; см. [матрицу совместимости](docs/COMPATIBILITY.md#91-экспериментальный-stdio-mvp-реальные-клиенты).

## Перенос, диагностика и HTTP

Для переноса между базами используйте файловые команды [`export` и `import`](docs/MCP_API.md#8-экспорт).
Для диагностики и восстановления отсутствующих файлов см. [`doctor` и `project`](docs/usage/doctor.md).
Сервер [Streamable HTTP](docs/usage/http.md) запускается отдельно и требует bearer-токен.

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

## Проверки стабилизации

См. [отчёт Developer](docs/testing/DEVELOPER_TEST_REPORT.md),
[платформенную матрицу](docs/testing/PLATFORM_TEST_MATRIX.md) и
[замеры MCP](docs/testing/PERFORMANCE_REPORT.md). Результаты прямых
вызовов Codex, подключения OpenCode CLI и модельных испытаний разделены
в [матрице совместимости](docs/COMPATIBILITY.md).
