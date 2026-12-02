# Матрица ОС и Python

`requires-python = ">=3.12"`. CI в `.github/workflows/ci.yml` задаёт девять
комбинаций: Ubuntu, Windows, macOS × CPython 3.12, 3.13, 3.14. Конфигурация
проверена по файлу; запуск CI этим этапом не выполнялся.

| ОС | Python | Способ | Тесты | Сборка | Статус |
|---|---|---|---|---|---|
| Windows 11 Pro, 10.0.26300, x64 | 3.14.10 | Локальный uv и установленный wheel | 39 passed, 1 skipped: symlink (WinError 1314) | wheel и sdist собраны | PASSED |
| Windows 11 Pro, 10.0.26300, x64 | 3.12 | Нет установленного интерпретатора | — | — | NOT_TESTED |
| Windows 11 Pro, 10.0.26300, x64 | 3.13 | Нет установленного интерпретатора | — | — | NOT_TESTED |
| Ubuntu, версия не определена | 3.12 | Нет пользовательского WSL; Linux Docker engine недоступен | — | — | NOT_TESTED |
| Ubuntu, версия не определена | 3.13 | То же | — | — | NOT_TESTED |
| Ubuntu, версия не определена | 3.14 | То же | — | — | NOT_TESTED |
| macOS, версия не определена | 3.12 | Нет среды исполнения | — | — | NOT_TESTED |
| macOS, версия не определена | 3.13 | То же | — | — | NOT_TESTED |
| macOS, версия не определена | 3.14 | То же | — | — | NOT_TESTED |

На целевой ОС с установленной версией CPython повторить для `X.Y`:

```shell
uv sync --python X.Y --locked --extra dev --no-editable
uv run --no-sync pytest -q -rs
uv run --no-sync ruff check src tests scripts
uv run --no-sync ruff format --check src tests scripts
uv run --no-sync mypy
uv build --python X.Y --out-dir dist
uv pip install --reinstall --no-deps dist/checklist_llm_mcp-0.1.0.dev0-py3-none-any.whl
uv run --no-sync checklist-llm-mcp --help
uv run --no-sync pytest -q tests/test_stdio.py
```
## Независимая приёмка 01 — `974cd7c`

| ОС | Python | Статус | Результат |
|---|---|---|---|
| Windows 11 x64 build 26300 | 3.14.10 | PASSED | Свежий wheel: 39/0/1; Ruff, mypy; junction проверен. |
| Windows | 3.12 / 3.13 | NOT_TESTED | Установленных интерпретаторов в `py -0p` нет. |
| Linux | 3.12 / 3.13 / 3.14 | NOT_TESTED | WSL перечислил только служебный `docker-desktop`; подходящая среда не подтверждена. |
| macOS | 3.12 / 3.13 / 3.14 | NOT_TESTED | Среда недоступна. |
| Windows, symlink | 3.14.10 | SKIPPED | `test_database_path_rejects_linked_sidecar`: WinError 1314. |
| Windows, native sharing violation | 3.14.10 | NOT_TESTED | При удержании дочернего файла rename дал WinError 5; WinError 32 покрыт инъекцией в тесте. |

Повтор для каждой ОС (`<version>` = `3.12`, `3.13`, `3.14`):
`uv sync --python <version> --locked --extra dev --no-editable`,
`uv run --no-sync pytest -ra`, `uv run --no-sync ruff check src tests`,
`uv run --no-sync ruff format --check src tests`, `uv run --no-sync mypy --strict`,
`uv build`. Использовать свежий wheel или проверить совпадение исходников при повторном использовании кэша uv.
Девять записей CI-конфигурации не означают девять подтверждённых запусков.
