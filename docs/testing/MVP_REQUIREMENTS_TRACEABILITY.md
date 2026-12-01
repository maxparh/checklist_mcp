# Чек-лист реализации и проверка требований MVP

Номера и зависимости взяты из [утверждённого плана](../IMPLEMENTATION_PLAN.md).
Результаты текущих прогонов: [отчёт проверок](DEVELOPER_TEST_REPORT.md).

| Блок / ID | Приоритет | Зависимости | Результат и компонент | Критерий и способ проверки | Статус и доказательство |
|---|---|---|---|---|---|
| Core D-03–05, D-10–11 | P0 | D-01; D-03 → D-04 → D-05; D-04 и D-08 → D-10–11 | Модели, переходы, DAG, planner, транзакции `Store` | Полная матрица переходов, replay и отрицательные тесты гейта | Частично: `tests/test_storage.py`, `tests/test_stdio.py` |
| Storage D-08–09 | P0 | D-02–03 → D-08; D-06 и D-08 → D-09 | SQLite, миграции, журнал, проекции и `doctor` | Проверки конкурентных процессов, crash/restart и восстановления проекций | Частично: rollback, replay, конкурентный start и restart подтверждены |
| State transfer D-12 | P0 | D-06, D-08 | Снимки, проверка истории и файловый CLI | Round-trip большого файла, коллизии и испорченная история без записи | `tests/test_snapshot.py`: перенос, квитанции, откат, финализация |
| Transport D-13–15 | P0 | D-05 и D-10–12 → D-13; D-07 и D-13 → D-14; D-09, D-12 и D-14 → D-15 | Бюджеты, FastMCP, HTTP | stdio modern/legacy, HTTP SDK, размеры полезной нагрузки и wire | `tests/test_stdio.py`, `tests/test_http.py`, `tests/test_budgets.py`; [stdio wire/p95](PERFORMANCE_REPORT.md) |
| Security D-02, D-15 | P0 | D-01 → D-02; зависимости D-15 выше | Изоляция файлов и HTTP guard | Отказы по путям, правам, Host, Origin, Bearer и размеру до парсинга | Открыто: полный набор тестов не выполнен |
| Reporting D-06–07 | P1 | D-03 → D-06; D-04 → D-07 | Markdown из SQLite, политика и подсказки | Golden, экранирование, хэш, поля отчёта, переносимый workflow | Частично: stdio подтверждает совпадение хэша и ресурса |
| Testing and CI D-01 | P0 | Архитектурное ревью | Lock, CI, граница импортов, упаковка | Матрица ОС/Python, strict mypy, Ruff, stdio smoke | Частично: воспроизведён baseline, исправлен editable stdio |
| Integration readiness D-16–17 | P1 | D-14–15 → D-16; D-15–16 → D-17 | Сниппеты, wheel, handoff | Установка wheel, целевые harness, матрица AC и передача | Wheel и прямой Codex RPC подтверждены; OpenCode CLI подключён, модельный повтор не вызвал tool. [Матрица платформ](PLATFORM_TEST_MATRIX.md) |

AC-06: сценарии старого писателя, прерывания процесса, отказа публикации,
порчи каждого файла пары и восстановления из SQLite сопоставлены с тестами
в [отчёте стабилизации](../../.handoff/reports/06-developer-final-stabilization.md).
Ручная проверка читаемости и достаточности передачи остаётся за Reviewer.
