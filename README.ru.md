# Checklist LLM MCP

[English](README.md) · [Установка агентом](AGENT_INSTALL.md)

**Экспериментальная alpha `v0.1.0-alpha` (пакет Python `0.1.0a0`).**
Чек-лист помогает агенту не терять план при смене сессии. Локальный MCP-сервер
хранит задачи, статусы, методы и доказательства в SQLite, проверяет выполнение
обязательных задач перед закрытием и формирует Markdown. Работу выполняет
агент; собственной LLM у сервера нет.

## Быстрый старт

Нужны Python 3.12+, Git, [uv](https://docs.astral.sh/uv/) и MCP-клиент с локальным
stdio. После публикации замените `OWNER/REPOSITORY` на адрес репозитория:

```sh
git clone --branch v0.1.0-alpha https://github.com/OWNER/REPOSITORY.git
cd REPOSITORY
uv sync --locked --no-editable
uv run --no-sync checklist-llm-mcp --help
uv run --no-sync python -c "import sys,uuid; print(sys.executable); print(uuid.uuid4())"
```

Подставьте выведенный абсолютный путь к Python и UUID в конфигурацию. Для
каждой отдельной рабочей области используйте собственный UUID.

- **OpenCode V2:** добавьте запись из [`examples/opencode.json`](examples/opencode.json)
  в раздел `mcp.servers` файла `opencode.json(c)`. Проверьте `opencode mcp list`.
- **Codex:** добавьте секцию из [`examples/codex.toml`](examples/codex.toml)
  в `~/.codex/config.toml` либо `.codex/config.toml` доверенного проекта.
  В новой сессии проверьте `/mcp`.

> Используй Checklist LLM: проверь тестовые данные, опиши выводы и проверь
> результат. Показывай прогресс по чек-листу, а в конце верни Markdown и ID.

См. [инструкцию для агента](docs/usage/agent.md) и
[отчёт реального stdio-прогона](examples/alpha-smoke-report.md):

```markdown
- [x] T-001 — Verify inventory
  - Status: completed

        Method: 'Read fixture and compare its content to the expected label'
```

## Продолжение работы

Сохраните UUID проекта, каталог данных и ID чек-листа. В другой сессии попросите
агента возобновить этот чек-лист, прежде чем создавать новый. SQLite находится
в `projects/<UUID>/checklist.sqlite3` внутри пользовательского каталога данных;
его можно указать через `--data-dir` или `CHECKLIST_DATA_DIR`.

| Инструмент | Назначение |
|---|---|
| `checklist_llm` | Продолжение, создание, активация, перепланирование, отмена, импорт |
| `checklist_next` | Текущие и готовые задачи, причины блокировки |
| `checklist_get` | Статусы, детали и события |
| `checklist_update` | Начало с методом, блокировка, переоткрытие |
| `checklist_complete` | Исход, результат и доказательства |
| `checklist_add` | Добавление задач |
| `checklist_finalize` | Закрытие после проверки обязательных задач |
| `checklist_export` | Markdown, JSON или JSONL |

## Совместимость и ограничения

| Клиент | Статус |
|---|---|
| FastMCP stdio | Tested: полный цикл на Windows / Python 3.14 |
| OpenCode V2 CLI | Partially tested: модель выполнила 3/3 синтетических задач и экспортировала Markdown |
| Codex | Partially tested: ранее — каталог и прямой RPC `resume` |
| Claude Code | Experimental: есть документированный пример, запуск не проверялся |
| OpenCode Desktop, DeepSeek Harness, Hermes Agent, Pi Coding Agent | Not tested |

Поведение в других модельных сценариях не подтверждено и зависит от модели и
разрешений клиента. См. [пример для Claude Code](examples/claude-code.md) и
[примеры для остальных клиентов](examples/other-clients.md).
Используйте stdio в доверенной однопользовательской среде.
На Windows сервер не проверяет ACL — выберите приватный каталог своей учётной
записи. Не выставляйте экспериментальный HTTP в публичную сеть. Описания
включаются в новые финальные отчёты; активные и старые отчёты могут их не содержать.
Сохраняйте оригинальные экспорты, если нужны исторические отчёты.

## Другие способы установки

```sh
uv tool install --from "git+https://github.com/OWNER/REPOSITORY.git@v0.1.0-alpha" checklist-llm-mcp
uvx --from "git+https://github.com/OWNER/REPOSITORY.git@v0.1.0-alpha" checklist-llm-mcp --help
python -m pip install "git+https://github.com/OWNER/REPOSITORY.git@v0.1.0-alpha"
```

В локальном клоне используйте `python -m pip install .` в виртуальном окружении.
Для `uv tool install` можно указать абсолютный путь к исполняемому файлу из
`uv tool dir --bin`, убрав `-m checklist_llm_mcp` из аргументов.

## Диагностика, обновление и удаление

- Если сервер не подключается, проверьте абсолютный путь, `--help`, область
  конфигурации и разрешения MCP. Если список пуст, проверьте UUID, каталог
  данных и учётную запись. Дополнительно: [`doctor`](docs/usage/doctor.md).
- При конфликте ревизии перечитайте состояние перед новой попыткой.
- Для обновления остановите сервер, сохраните данные, переключитесь на выбранный
  тег и повторите `uv sync --locked --no-editable` либо установку из нового Git ref.
- Для удаления уберите только запись `checklist` из конфигурации, затем удалите
  пакет через `uv tool uninstall checklist-llm-mcp` или
  `python -m pip uninstall checklist-llm-mcp`. Данные хранятся отдельно.

## Лицензия

См. `LICENSE`, если он есть в опубликованном репозитории. Этот кандидат в релиз
не предоставляет лицензионных прав; выбор лицензии перед open-source публикацией
остаётся за владельцем.
