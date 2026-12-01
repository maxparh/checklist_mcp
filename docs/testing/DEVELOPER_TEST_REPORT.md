# Проверки Developer

## Implementation baseline

`main`, HEAD `cc4a789ad37a103961a394069923c44f63b8d4ab`. До начала работы
в дереве уже были изменения ревью в README, COMPATIBILITY и `.handoff/`,
а также два новых документа ревью. `src/` и `tests/` совпадали с HEAD.

| Проверка до правок продукта | Фактический результат |
|---|---|
| `python -m pytest -q -p no:cacheprovider --basetemp=tmp/dev-baseline-tests` (`tmp/research/.venv`) | 3 passed; stdio modern/legacy, восемь tools, перезапуск, replay и преждевременный finalize; SQLite rollback и конкурентный start |
| `python -m ruff check` | FAIL: FURB167 в `docs/review/probe_batch_ddl.py` |
| `python -m ruff format --check` | FAIL: обе пробы в `docs/review/` требуют форматирования |
| `python -m mypy` | PASS: четыре файла |
| Чистый `venv`, `pip install -e '.[dev]'` | Установка прошла; оба stdio-сценария падали из-за отсутствия схемы в editable layout |

Базис подтверждает вертикальный stdio-сценарий. Runtime `import` и `replan`
отклонялись заглушкой; CLI-переноса, HTTP, lock и CI нет.

## После исправления

В свежем editable-окружении `pytest -q --tb=short -p no:cacheprovider
--basetemp=tmp/dev-replan-fixed`: 4 passed, включая оба stdio-режима и
регрессию replan. `ruff check src tests` и strict mypy прошли. HTTP,
межплатформенные запуски и полевые испытания harness ещё не выполнялись.

Windows, CPython 3.14.10: `uv sync --locked --extra dev --no-editable`
установил пакет из локального wheel. В этом окружении: `pytest` — 5 passed,
включая оба stdio lifecycle; `ruff check src tests`, `ruff format --check src tests`
и strict mypy прошли. `uv build --out-dir tmp/developer-dist` собрал sdist и
wheel. GitHub Actions не запускался.

Повтор с регрессиями гейта (`--basetemp=tmp/dev-gate-fixed`): 7 passed.
Чистый wheel использован для stdio и сервиса; проверены отказы при
`pending`, `in_progress`, `blocked`, `failed`, попытке required skip,
неудовлетворённой зависимости, отсутствии метода или evidence, а также
запрет финализации после `reset`.

## Continuation 02

Windows, CPython 3.14.10: `uv sync --locked --extra dev --no-editable`,
`ruff check src tests`, `ruff format --check src tests`, strict mypy и `uv build`
прошли. Набор проекта: **14 passed, 1 skipped** (Windows отказала в создании
symlink в тесте sidecar). Отдельно установлен собранный wheel, проверен CLI
entry point; sdist не содержит `tmp/`. В конфигурации pytest задан `testpaths`,
поскольку в первом прогоне обнаружение захватило временный кэш зависимостей.

- CLI перенёс **389 887 байт**; экспорт двух независимых баз побайтово совпал,
  исходная квитанция задачи воспроизвелась, восстановленный чек-лист закрыт.
- FastMCP-клиент по HTTP обнаружил 8 tools, вызвал `resume`, `init`, `get`;
  проверены повторный запуск и изоляция проекта, HTTP 401/403/413 и отсутствие
  токена в stdout/stderr. Существующие stdio modern/legacy тесты также прошли.
- Проверены Markdown, сбой и повтор публикации пары, `doctor` для отсутствующей
  и повреждённой базы, аварийный выход процесса до COMMIT, внешние ключи,
  отказ неизвестной схемы, пагинация 200 задач и бюджет `next`.
- OpenCode CLI 2.4.3 через общий сервис показал `checklist connected`.
  Ollama `qwen3:1.7b` выполнила реальный read-only `resume` по точному коду вызова.
  Более общая подсказка привела к вымышленному вызову `checkStatus`. В
  `--standalone` изолированный проект не обнаружил MCP. Codex не найден в PATH;
  повторная проверка не выполнена.

GitHub Actions и другие ОС не запускались. Исторические пробы Ruff сохранены.

## Финальная стабилизация

Windows 11 Pro build 26300, CPython 3.14.10: **39 passed, 1 skipped**
из явно установленного wheel (`python -m pytest -q -rs --basetemp=tmp/stabilization-wheel-release`).
Пропуск — sidecar symlink, WinError 1314. Реальный Windows junction проверен.
`uv sync --locked --extra dev --no-editable`, `uv build`, установка собранного
wheel, CLI `--help`, Ruff check/format (`src tests scripts`) и strict mypy прошли.

Набор включает сбои и конкуренцию файловых проекций, границы HTTP, UTF-8
и снимков, длинный журнал (5 999 событий при переносе), отказ перезаписи,
изоляцию, completion gate, replan, идемпотентность, SQLite crash recovery,
stdio modern/legacy, HTTP SDK, CLI round-trip 389 887 байт и `doctor`.
Сценарии и остаток приёмки:
[отчёт стабилизации](../../.handoff/reports/06-developer-final-stabilization.md).
Результаты измерений и платформ: [wire/p95](PERFORMANCE_REPORT.md),
[ОС/Python](PLATFORM_TEST_MATRIX.md).
