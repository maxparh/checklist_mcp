# Отчёт Developer — экспериментальный stdio MVP

Экспериментальный сценарий пройден. Владелец разрешил эту реализацию до
архитектурной приёмки. Независимая приёмка редакции 02 ожидается; D-01
остаётся заблокированным. Формальные задачи D-01–D-17 этим отчётом не закрываются.

## Реализация

Использованы входные и выходные схемы редакции 02 и SQL DDL v1. Ядро импортирует
только стандартную библиотеку, FastMCP отвечает за stdio, схемы, инструкции и два
ресурса. UUID проекта задаёт оператор; `resume` читает указатель и список из SQLite.
`BEGIN IMMEDIATE` объединяет проверку квитанции/ревизии, изменения данных, событие
и новую квитанцию. При закрытии в ту же транзакцию входит очистка указателя.
Строгий гейт общий для `next` и `finalize`.

Инструменты: `checklist_llm` (`resume/init/activate/reset`), `checklist_get`,
`checklist_next`, `checklist_add`, `checklist_update`, `checklist_complete`,
`checklist_finalize`, `checklist_export`. Установка, запуск и конфиги:
[README](../../README.md).

## Фактические проверки

Windows, Python 3.14.10, SQLite 3.50.4, FastMCP 4.2.6, MCP SDK 2.3.0.

| Проверка | Результат |
|---|---|
| `python -m pip install .` | Локальный wheel собран и установлен. |
| `python -m pytest -q -p no:asyncio -p no:cacheprovider --basetemp=tmp/mvp-final-tests` | **3 passed**. Два реальных stdio-сценария (2026-07-28 и legacy) и тест SQLite. |
| stdio: `tools/list` и три зависимые задачи | 8 инструментов; чтение трёх локальных файлов с записью SHA-256 в evidence; ранний `finalize` → `E_FINALIZE`, bypass → `E_INPUT`, устаревшая запись → `E_CONFLICT`. |
| stdio: завершение и восстановление | Новый процесс восстановил `in_progress`; следующий увидел финал на ревизии 8, данные задачи и прежнюю квитанцию. Хэш экспорта совпал с хэшем финала, ресурс вернул тот же отчёт. `integrity_check=ok`, `foreign_key_check=[]`. |
| SQLite: сбой второй вставки, повтор, два старта | Откат незавершённого batch вместе с перестановкой задач и ревизией; повтор успешного batch вернул те же ID; из двух конкурирующих стартов с одной ревизией прошёл один. |
| `ruff check src tests`, `ruff format --check src tests`, `mypy`, `mypy --platform linux` | Прошли. Последняя команда проверяет типы ветки Linux, а не запуск на Linux. |
| `probe_batch_ddl.py`, `probe_mcp_schema.py` | DDL, откаты и ограничения прошли; 9 примеров, 8 инструментов, 10 отрицательных проверок, хэш образца совпал. |
| Реальный Codex CLI `0.171.0-alpha.13.2` | `codex app-server --stdio` в изолированном `CODEX_HOME`. После `initialize` запрос `mcpServerStatus/list` вернул `checklist` со всеми 8 инструментами. Проверено подключение и каталог; ход задачи проверял MCP-клиент без LLM. |
| Реальный OpenCode V2 `2.4.3` | Проектный пример и запись через `mcp add` проверены в изолированном каталоге. `mcp list` ответил `No MCP servers configured`; `/api/mcp` с явным каталогом вернул `data:[]`. Подключение не подтверждено; причина не установлена. |

## Известные ограничения и технический долг

- Реализован stdio. Streamable HTTP, `doctor`, файловые проекции, CLI-перенос и
  штатный импорт отсутствуют. `checklist_llm(replan/import)` отклоняется с
  `E_STATE`; ветви остаются в опубликованной канонической входной схеме.
- Inline export ограничен 256 KiB. Нет CLI для больших снимков, проверки
  переносимости, верхнего бюджета истории или резерва для закрывающей операции.
- Текущий Markdown — детерминированный отчёт по задачам с изоляцией текста в
  блоках кода; оформление, метаданные и последние 20 событий ADR-011 ещё не
  реализованы. Современный ответ дублирует данные в JSON-тексте для fallback;
  полный wire-бюджет и размер каталога не измерялись.
- Windows ACL устанавливает оператор; сервер не проверяет их автоматически.
  Проверка путей выполнена при старте CLI, не перед каждым открытием БД. Нужны
  проверки crash recovery, миграций, полного автомата и security golden.
- Нет lock-файла, архитектурного теста импортов и CI 3×3; исполнение проверено
  на Windows/Python 3.14.10. Межклиентский переход OpenCode → Codex и выполнение
  сценария реальной моделью не проверены.

## Изменённые файлы и Git

Ветка `main`, родитель `1fcb50138a17e00476bd1ae1ec03a545ebdbf824`. Коммит MVP:
`git log -1 --format=%H -- .handoff/reports/02-developer.md`.

```text
README.md
examples/codex.toml
examples/opencode.json
pyproject.toml
src/checklist_llm_mcp/__init__.py
src/checklist_llm_mcp/__main__.py
src/checklist_llm_mcp/core.py
src/checklist_llm_mcp/schema.sql
src/checklist_llm_mcp/server.py
tests/test_stdio.py
tests/test_storage.py
.handoff/CHECKLIST.md
.handoff/HANDOFF.md
.handoff/STATE.json
.handoff/WORKLOG.md
.handoff/reports/02-developer.md
```

Следующая роль — Architecture Reviewer. Для архитектурной приёмки сравнить
архитектурные коммиты, указанные в handoff. Экспериментальный код можно независимо
воспроизвести по README и таблице проверок; результаты не заменяют приёмку.
