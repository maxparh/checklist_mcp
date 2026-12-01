# Developer MVP Continuation 02

Статус: **PARTIALLY_COMPLETED**. Следующая роль: **Developer**.

## Перенос состояния

Базис: `main` / `35d5ade`. Коммит переноса: `6840b05`.
Изменены `core.py`, `snapshot.py`, `__main__.py` в `src/checklist_llm_mcp/`,
`tests/test_snapshot.py` и `docs/MCP_API.md`.

CLI и MCP используют одну транзакцию импорта и общий формат снимка. Проверяются
checksum, версия, последовательность событий, хэши восстановленного состояния,
основные инварианты задач и сохранённые ответы. CLI проверен на файле 389 887
байт: разные SQLite-базы под одним UUID проекта, повтор запроса, побайтовое
равенство экспорта, повтор исходной квитанции задачи, продолжение и финализация.
Повреждённые снимки, лимит inline, коллизия UUID и ошибка SQL при вставке
квитанции покрыты отдельным тестом. Переносится scope чек-листа; проектная
ревизия и проектные квитанции локальны по `docs/DATA_MODEL.md` §7.

Проверки в Windows с исходниками через `PYTHONPATH=src` и интерпретатором
`tmp/developer-locked/Scripts/python.exe`: pytest — 9 passed, Ruff check —
успешно, strict mypy — успешно. Реальный stdio входит в набор pytest.
HTTP, независимая агентная приёмка и повторная сборка на этом шаге не выполнялись.

## Продолжение после переноса

| Коммит | Результат | Затронутые файлы |
|---|---|---|
| `0506c2b` | Markdown с прогрессом, критериями и деталями; публикация пары по ревизии после COMMIT | `core.py`, `projection.py`, `__main__.py`, `snapshot.py`, `tests/test_projection.py` |
| `df433ad` | Read-only `doctor`, история из последних 20 событий в отчёте; повторная проверка проекций | `doctor.py`, `projection.py`, `core.py`, `snapshot.py`, `__main__.py`, `tests/test_doctor.py`, `tests/test_projection.py`, `docs/usage/doctor.md` |
| `6ee4eef` | Stateless Streamable HTTP, bearer, Host/Origin, ограничение 2 MiB | `http.py`, `server.py`, `__main__.py`, `tests/test_http.py`, `docs/usage/http.md` |
| `565da72` | Проверка компактной навигации и пагинации 200 задач | `tests/test_budgets.py` |
| `61f13f2` | Аварийный выход процесса, внешние ключи, несовместимая версия SQLite, тест sidecar; ограничение обнаружения pytest | `tests/test_recovery.py`, `pyproject.toml` |

Указанные Python-модули находятся в `src/checklist_llm_mcp/`.
На Windows / CPython 3.14.10 итоговые **14 passed, 1 skipped**;
Ruff check/format, strict mypy, lock sync и `uv build` прошли. Собранный wheel
переустановлен и CLI entry point запускается. Подробнее: [отчёт проверок](../../docs/testing/DEVELOPER_TEST_REPORT.md)
и [матрица](../../docs/testing/MVP_REQUIREMENTS_TRACEABILITY.md).

## Открыто и приоритет следующего агента

1. **Developer**: закрыть непокрытые AC-06 (sharing violation, невалидные файлы и
   обратный порядок разных ревизий), ошибки чтения/записи и проверки путей с
   доступным symlink/junction. Пробу записи `doctor` не запускает; он проверяет права.
2. Сверить перенос с полным набором сценариев §7 `docs/DATA_MODEL.md`, включая
   предельные размеры CLI, импорт закрытого состояния, ограничения времени
   и производительность на длинном журнале.
3. Измерить полный MCP wire-ответ и p95 по `docs/TEST_STRATEGY.md`; перепроверить
   Codex app-server с доступным CLI и отдельным `CODEX_HOME`. OpenCode через
   общий сервис выполнил `resume` по точной подсказке; самостоятельный выбор tool
   1.7B не подтверждён, `--standalone` не обнаружил MCP в тестовом каталоге.
4. Проверить чистую матрицу ОС/Python. Затем передать независимому Reviewer /
   Tester по `docs/review/LLM_ACCEPTANCE_TEST_PLAN.md`.
