# Чек-лист реализации и проверка требований MVP

## Независимая приёмка 01

| Requirement ID | Test | Method | Expected | Actual | Evidence | Status |
|---|---|---|---|---|---|---|
| AC-01 | Жизненный цикл | modern/legacy stdio и in-memory | От resume до отчёта | Полный штатный цикл и 8 инструментов | `test_stdio.py`, [probe](evidence/acceptance-01/review_probe.py) | PASSED |
| AC-02 | Completion gate | stdio, in-memory, storage | `E_FINALIZE` и блокировки без мутации | Проверенные отказы сохраняют состояние | `test_stdio.py`, `test_storage.py`, probe | PASSED |
| AC-03a | Продолжение после перезапуска | Два MCP-процесса и новая сессия | Продолжение по сохранённому состоянию | Replay и ревизия совпали | [process probe](evidence/acceptance-01/process_probe.py), `test_stdio.py` | PASSED |
| AC-03b | Реальная передача | OpenCode → Codex | Независимая модель продолжает работу | Модельная передача не состоялась | [Инструкция](CROSS_HARNESS_TEST_RESULTS.md) | AWAITING_USER_TEST |
| AC-04 | Повторы, старые ревизии, конкуренция | Два процесса и тесты хранилища | Ни дублирования, ни потери данных | start/start, stale и replay прошли; гонка replan/finalize не проверена | [Отчёт](INDEPENDENT_TEST_REPORT.md) | NOT_TESTED |
| AC-05 | Harness и ограничения | Код, документация, запуски двух клиентов | stdio или точное ограничение по каждому | Проверены Codex app-server и shared OpenCode, ряд клиентов только документирован | [Матрица](../COMPATIBILITY.md) | NOT_TESTED |
| AC-06 | Достаточность отчёта | Ручной просмотр реальных проекций | Достаточный контекст выполнения | Утеряно поле description | [MVP-REV-001](MVP_ISSUES.md) | FAILED |
| AC-07 | Некорректное состояние | stdio, хранилище, in-memory | Циклы, неизвестные зависимости и пустые доказательства отклонены | Регрессионный набор прошёл | [Отчёт](INDEPENDENT_TEST_REPORT.md) | PASSED |
| AC-08 | Перенос | CLI, MCP in-memory, тесты snapshot | Точное равенство, откат, >256 KiB CLI | CLI 389 887 Б и контроль MCP прошли; после `reopen` собственный снимок отклоняется | [MVP-REV-003](MVP_ISSUES.md), [вывод](evidence/acceptance-01/probes.txt) | FAILED |
| AC-09 | ОС/Python, mypy и Ruff | Windows 11 / 3.14.10; CI config | 9 комбинаций и статические проверки | 1 комбинация и линтеры; 8 запусков не подтверждены | [Матрица](PLATFORM_TEST_MATRIX.md) | NOT_TESTED |
| ADR-011 §7 | Windows ACL | Статическая трассировка | Небезопасные права отклоняются | ACL не проверяются | [MVP-REV-002](MVP_ISSUES.md) | FAILED |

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
