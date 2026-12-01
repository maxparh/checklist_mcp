# Архитектурные решения (ADR)

Каталог архитектурных решений проекта Checklist LLM MCP. Формат: контекст → решение → последствия.
Статусы: `accepted` (принято на этапе Architect), `proposed`, `superseded`.

| ADR | Название | Статус |
|-----|----------|--------|
| [ADR-001](ADR-001-runtime-and-python.md) | Runtime: Python 3.12+, пакетный менеджер uv, CI-матрица | accepted |
| [ADR-002](ADR-002-protocol-versions.md) | Версии MCP-протокола и совместимость ревизий | accepted |
| [ADR-003](ADR-003-fastmcp-version.md) | FastMCP 4.x как интерфейсный слой | accepted |
| [ADR-004](ADR-004-storage-sqlite.md) | Хранилище: SQLite + производные экспорты | accepted |
| [ADR-005](ADR-005-tool-surface.md) | Восемь инструментов и компактный ответ | accepted, уточнён ADR-011 |
| [ADR-006](ADR-006-concurrency.md) | Конкурентный доступ и идемпотентность | accepted |
| [ADR-007](ADR-007-agent-directives.md) | Доставка инструкций агенту (`instructions` + ресурс-политика) | accepted |
| [ADR-008](ADR-008-markdown-report.md) | Отчётность: Markdown-рендер из снимка | accepted |
| [ADR-009](ADR-009-http-security.md) | Безопасность Streamable HTTP и stdio | accepted |
| [ADR-010](ADR-010-distribution.md) | Распространение пакета и конфигурации harness | superseded |
| [ADR-011](ADR-011-architecture-review-revision.md) | Строгий гейт, изоляция проекта, перенос и транзакционные повторы | accepted |

Правило: изменение принятого решения оформляется новым ADR со ссылкой на заменяемый.
