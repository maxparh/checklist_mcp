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
