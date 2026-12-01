# Матрица трассировки требований

Статус оценивает архитектурное покрытие, а не наличие работающего кода. `COVERED` — решение и проверка определены; `PARTIALLY_COVERED` — существенная часть не определена; `NOT_COVERED` — отсутствует применимое решение; `CONTRADICTION` — источники дают несовместимые обещания. Номера FR/AC — из [PROJECT](../PROJECT.md); номера замечаний — из [реестра](ARCHITECTURE_ISSUES.md).

| ID | Исходное требование | Архитектурное решение | Подтверждающий документ / проверка | Статус |
|---|---|---|---|---|
| R-01 | Декомпозиция цели | Модель harness готовит план; сервер валидирует и сохраняет. FR-01 приписывает анализ самому `init`. | [API §1, §10](../MCP_API.md); AC-01 проверяет передачу, нужен сценарий «цель → план» | CONTRADICTION |
| R-02 | Структурированный чек-лист (FR-01/05/12) | `PlanTask`, стабильные ID, критерии, обязательность, порядок. | [Модель §4, §8](../DATA_MODEL.md); AC-01/07, D-03/10 | COVERED |
| R-03 | Последовательная работа, приоритеты, блокировки (FR-08/09/13/15) | `next` → `update` → `complete`, приоритет + позиция, блокеры. | [Модель §3–4](../DATA_MODEL.md); [стратегия §4](../TEST_STRATEGY.md), 002 | CONTRADICTION |
| R-04 | Управление зависимостями (FR-03/17) | Валидация DAG, проверки переходов; reopen и skipped создают неоднозначность. | [Модель §4](../DATA_MODEL.md); AC-07, 002 | PARTIALLY_COVERED |
| R-05 | Добавление, изменение, отмена и аудит (FR-04/05/06/21) | `add`, `update`, `replan`, `reset`, транзакционные события. Требуются правила сохранения обязательств, повторов и переноса ID. | [API §1/4–6](../MCP_API.md), [модель §5/9](../DATA_MODEL.md); D-10/11, 001/004/005 | PARTIALLY_COVERED |
| R-06 | Сохранять прогресс между сессиями (FR-02/31/32) | SQLite/WAL, ID и `ACTIVE`; окно между SQL и маркером. | [Архитектура §7](../ARCHITECTURE.md); AC-03/04, 003 | PARTIALLY_COVERED |
| R-07 | Метод, результат и подтверждающие артефакты (FR-12/14/15/19) | `complete` валидирует непустые поля; хранит ссылки/заметки, не копирует внешние файлы. | [API §6](../MCP_API.md), [модель §4](../DATA_MODEL.md); AC-07, D-11, добавить отрицательный тест без метода | COVERED |
| R-08 | Оценка качества выполненной работы | Модель/человек должны проверять результат средствами harness; сервер проверяет наличие и согласованность полей, критерии — текст. | [Архитектура §1, §6.3](../ARCHITECTURE.md), [API §6](../MCP_API.md); AC-01/06 не требуют внешней проверки | PARTIALLY_COVERED |
| R-09 | Незакрытый обязательный пункт запрещает успех (FR-07/10/11) | Серверный гейт, но доступный агенту waiver, `allow_failed` и replan ослабляют его. | [API §1/6–7](../MCP_API.md); AC-02, 001 | CONTRADICTION |
| R-10 | Markdown-отчёт (FR-28–30) | Детерминированный рендер, метки ревизии, проекции и усечение. | [ADR-008](../adr/ADR-008-markdown-report.md); AC-06, D-06/09/12, 007 | PARTIALLY_COVERED |
| R-11 | Аварийное восстановление (FR-02/21/32) | SQL откатывает незавершённое; возобновление опирается на указатель и сохранённый метод. | [ADR-006](../adr/ADR-006-concurrency.md); AC-03 проверяет restart, crash windows и потеря ответа — 003/005 | PARTIALLY_COVERED |
| R-12 | Другой harness на той же машине (FR-31/32) | Общие `data_dir`, ключ проекта, ID, рабочие файлы. | [Архитектура §7.4](../ARCHITECTURE.md); AC-03 имитирует harness, 003 | PARTIALLY_COVERED |
| R-13 | Другой компьютер/облако (FR-24/33; FR-34 желательное) | Экспорт/импорт JSON; локальные файлы переносятся отдельно. | [Модель §7](../DATA_MODEL.md); AC-08, 004 | PARTIALLY_COVERED |
| R-14 | Python + самостоятельный FastMCP, единое ядро CLI, без LLM | Python 3.12+, адаптер FastMCP, stdlib/Pydantic в ядре, CLI делегирует сервисам. | [Архитектура §2/4–5](../ARCHITECTURE.md), [ADR-003](../adr/ADR-003-fastmcp-version.md); тест импортов, AC-10 | COVERED |
| R-15 | Стандарт MCP, stdio и Streamable HTTP | Tools, текстовый fallback, SDK negotiation; HTTP предусмотрен в MVP по AGENTS. | [ADR-002/009](../adr/README.md); AC-01/12, legacy и границы доступа — 003/009 | PARTIALLY_COVERED |
| R-16a | OpenAI Codex | stdio/HTTP, подключение через TOML/CLI. | [COMPATIBILITY §3](../COMPATIBILITY.md), AC-05, `documented` | COVERED |
| R-16b | OpenCode | V2 `mcp.servers`, stdio/HTTP, `codemode:false` для прямых вызовов. | [COMPATIBILITY §4](../COMPATIBILITY.md), AC-05, `documented` | COVERED |
| R-16c | Claude Code | stdio/HTTP, конфиг/CLI; поведение instructions требует проверки. | [COMPATIBILITY §5](../COMPATIBILITY.md), AC-05, `documented` | COVERED |
| R-16d | DeepSeek Harness | Профиль и MCP client, stdio/HTTP, нормализация имён. | [COMPATIBILITY §6](../COMPATIBILITY.md), AC-05, `documented` | COVERED |
| R-16e | Hermes Agent | Конфиг `mcp_servers`; не делать инструкции обязательным каналом. | [COMPATIBILITY §7](../COMPATIBILITY.md), AC-05, `documented` | COVERED |
| R-16f | Pi Coding Agent | stdio/HTTP, direct exposure для явных tool calls. | [COMPATIBILITY §8](../COMPATIBILITY.md), AC-05, `documented` | COVERED |
| R-17 | Малые локальные модели, компактность (FR-22/23/25–27) | 8 tools, волны, text fallback, hints; профиль меняет схему, крупные поля конфликтуют с лимитами. | [API §0/11](../MCP_API.md); D-13/14, AC-11, 006 | PARTIALLY_COVERED |
| R-18 | Без GUI; CLI и потенциальный GUI используют общее ядро | GUI вне MVP; CLI и FastMCP вызывают сервисы. Будущему GUI достаточно того же интерфейса; отдельный GUI контракт не нужен. | [PROJECT §6](../PROJECT.md#6-границы-mvp), [архитектура §4–5](../ARCHITECTURE.md); архитектурный тест | COVERED |
| R-19 | Публичный релиз и автоматическая установка не приоритет | Push/релиз требуют согласия; distribution ADR и AC-10 всё же ставят публично-индексный запуск и генератор в критический путь. | [ADR-010](../adr/ADR-010-distribution.md), [план D-16/17](../IMPLEMENTATION_PLAN.md), 009 | PARTIALLY_COVERED |
| R-20 | Безопасность и переносимость ОС | Границы путей, локальные файлы, bearer/Origin, CI; коллизии, лимиты и области токена требуют решения. | [ADR-009](../adr/ADR-009-http-security.md), AC-09/12, 003/008/009 | PARTIALLY_COVERED |
