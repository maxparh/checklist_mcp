# MVP Acceptance Review — Iteration 01

**Technical MVP: REJECTED. Real LLM Acceptance: PARTIALLY_VERIFIED. Cross-harness Acceptance: AWAITING_USER_TEST. Итог: REJECTED.** Следующая роль — Developer: закрыть MVP-REV-001–003 и вернуть пакет на независимую проверку.

Базис `main` / `974cd7c8fdf08b0f08f807f8cccaf3783f4fbe31`. [Прогоны и команды](INDEPENDENT_TEST_REPORT.md) · [Реестр дефектов](MVP_ISSUES.md) · [Доказательства](evidence/acceptance-01/) · [LLM](LLM_ACCEPTANCE_RESULTS.md) · [Передача](CROSS_HARNESS_TEST_RESULTS.md).

## Чек-лист направлений

| Направление | Метод | Результат и доказательство |
|---|---|---|
| Code Review | Сопоставление кода, ADR и тестов | Транзакционная граница и отделение FastMCP подтверждены; три HIGH. [Реестр](MVP_ISSUES.md) |
| Functional Testing | Lock, сборка, свежий wheel, тесты, CLI | 39/0/1, два entry point, Ruff, mypy. [Отчёт](INDEPENDENT_TEST_REPORT.md) |
| Negative Testing | stdio, локальный клиент и тесты Storage | Gate, пустые evidence, зависимости, replan, reset, stale; полная матрица не исчерпана. [Probe](evidence/acceptance-01/review_probe.py) |
| MCP Protocol Testing | Клиенты по in-memory, modern/legacy stdio и HTTP | Восемь инструментов; HTTP лишь по штатным сценариям теста. [Отчёт](INDEPENDENT_TEST_REPORT.md) |
| Storage and Recovery | Процессы start/start, рестарт, crash, replay | Один победитель, `E_CONFLICT`, точный replay. [Probe](evidence/acceptance-01/process_probe.py) |
| State Transfer | CLI и MCP между отдельными SQLite | 389 887 байт, точное равенство; тестовый импорт 5 999 событий. Импорт собственного снимка после reopen отклонён. [Отчёт](INDEPENDENT_TEST_REPORT.md) |
| Security Testing | Защитное ревью кода и штатные проверки | HTTP, UUID, junction и запрет перезаписи прошли; пропущен symlink, нет ACL-проверки Windows. [Реестр](MVP_ISSUES.md) |
| Markdown and User Experience | Чтение четырёх реально опубликованных файлов | Данные SQLite и байты проекции согласованы в прогонах; существенное описание отсутствует. [Фикстура](evidence/acceptance-01/simple.md) |
| Performance | Fresh wheel, 30 локальных повторов | 199/41: 887 Б wire, median 9,76 мс, p95 11,30 мс, max 12,02 мс. [Данные](evidence/acceptance-01/benchmark.json) |
| Harness Compatibility | CLI discovery и app-server RPC | OpenCode shared L1; standalone без сервера; Codex app-server L3. [Матрица](../COMPATIBILITY.md) |
| Real LLM Acceptance | Явная активация в OpenCode/Ollama | Положительной трассы Checklist MCP нет. [Результаты](LLM_ACCEPTANCE_RESULTS.md) |
| Cross-harness Handoff | Сопоставление требуемых доказательств и доступных интерфейсов | Обе стороны ожидают ручной модельной проверки. [Шаги](CROSS_HARNESS_TEST_RESULTS.md) |
