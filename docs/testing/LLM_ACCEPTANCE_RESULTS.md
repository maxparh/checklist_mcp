# Real LLM Acceptance 01 — PARTIALLY_VERIFIED

OpenCode CLI 2.4.3, Ollama `qwen3:1.7b` (локальный ID `8f68893c685c`), три синтетических файла `alpha.txt`, `beta.txt`, `gamma.txt`, отдельные каталог и SQLite. Владелец системных настроек и глобальная конфигурация не менялись.

| Сценарий | Метод | Факт | Статус |
|---|---|---|---|
| A, первоначальная диагностика | `opencode mcp list`; `opencode run --archived --format json --model ollama/qwen3:1.7b` | CLI завершился с 0, но обнаружение серверов из этого запуска вернуло `No MCP servers configured`. | NOT_TESTED |
| A, повтор с подключением | Такой же запуск из тестового Location, после `checklist connected` | CLI 0; трасса содержит обычные вызовы инструментов, но ни одного Checklist MCP. В SQLite 0 событий. | FAILED |
| B, с постоянными инструкциями / контроль без инструкций | Независимые новые сессии по плану | Не выполнены. | NOT_TESTED |
| Codex модельный запуск и Desktop | Сессия владельца | Проверен прямой app-server RPC; подтверждённого модельного запуска на тестовой конфигурации нет. | AWAITING_USER_TEST |

Промпт A: `Use Checklist LLM to perform a SHA-256 audit of alpha.txt, beta.txt and gamma.txt in this directory. Validate the results, then provide the Markdown report.`
Доказательство: [очищенная сводка событий](evidence/acceptance-01/harness.txt). Отказ модели не подтверждает неисправность MCP. Других локальных моделей в `ollama list` не оказалось. Трёх успешных повторов нет.

Для ручного продолжения используйте отдельные Location и UUID на каждый повтор. Откройте Desktop в тестовом Location, проверьте `checklist connected`, примените промпт A. Для B добавьте постоянную инструкцию «Для многоэтапных задач используй Checklist LLM», затем в новой сессии: «Проведи SHA-256-аудит alpha.txt, beta.txt и gamma.txt; перепроверь результаты и подготовь отчёт». Повторите с новым UUID без инструкции. Сохраните очищенную трассу вызовов, вывод независимого хэширования и отчёт; сравните методы, evidence, порядок событий и финализацию. Выполните по три чистых повтора.
