# Отчёт Architect — восстановление и редакция 02

**Редакция готова к независимой проверке.** Последнее независимое решение по прежней
редакции — `REJECTED` (6,33/10). Developer ждёт Architecture Reviewer.

## Базис и сравнение

Рабочая директория и Git-корень совпали; первоначально `main` без истории, одна
рабочая копия, три обещанных файла отсутствовали. Причина отсутствия не установлена.
Разрешённый владельцем локальный baseline: `f832ba59a0ed0741b23af8f2a40bb79ff70a9441`
(`docs: establish rejected architecture baseline`), 34 файла; рабочее дерево после
первого коммита было чистым. Незаданная авторская идентичность Git заменена для локальных
коммитов технической идентичностью агента, без изменения конфигурации.

Редакция — коммит, введший этот файл (`docs: resolve architecture review findings`).
Точный SHA из переданной истории: `git log -1 --format=%H -- .handoff/reports/01c-architecture-revision.md`.
Включение собственного SHA в содержимое коммита изменило бы этот SHA; оба полных SHA
указаны в итоговом сообщении. Протокол проверки дельты — в
[редакции 02](../../docs/review/ARCHITECTURE_REVISION_02.md).

## Фактические изменения

```text
.handoff/CHECKLIST.md
.handoff/HANDOFF.md
.handoff/STATE.json
.handoff/WORKLOG.md
.handoff/reports/01c-architecture-revision.md
AGENTS.md
docs/ARCHITECTURE.md
docs/COMPATIBILITY.md
docs/DATA_MODEL.md
docs/IMPLEMENTATION_PLAN.md
docs/MCP_API.md
docs/PROJECT.md
docs/TEST_STRATEGY.md
docs/adr/ADR-001-runtime-and-python.md
docs/adr/ADR-002-protocol-versions.md
docs/adr/ADR-004-storage-sqlite.md
docs/adr/ADR-005-tool-surface.md
docs/adr/ADR-006-concurrency.md
docs/adr/ADR-007-agent-directives.md
docs/adr/ADR-008-markdown-report.md
docs/adr/ADR-009-http-security.md
docs/adr/ADR-010-distribution.md
docs/adr/ADR-011-architecture-review-revision.md
docs/adr/README.md
docs/mcp-tools.schema.json
docs/review/ARCHITECTURE_REVISION_02.md
docs/review/BATCH_DDL_RESULT.md
docs/review/ISSUE_RESOLUTION_MATRIX.md
docs/review/MCP_EXAMPLES.json
docs/review/REVISION_CHECKLIST.md
docs/review/probe_batch_ddl.py
docs/review/probe_mcp_schema.py
```

## Результаты и передача

- [Матрица 001–011](../../docs/review/ISSUE_RESOLUTION_MATRIX.md) и
  [чек-лист](../../docs/review/REVISION_CHECKLIST.md) содержат причину, правку и доказательство.
- [Эксперимент SQLite](../../docs/review/BATCH_DDL_RESULT.md): исправленный DDL выполнен;
  batch, повтор, откат, уникальность и целостность проверены на Python 3.14.10 /
  SQLite 3.50.4. Старая схема воспроизводила `SQLITE_CONSTRAINT_UNIQUE` на второй задаче.
- Схемы MCP проверены `probe_mcp_schema.py`: девять примеров, десять отрицательных
  проверок, согласованный хэш примера. Walkthrough 12 сценариев — по контракту.
- На ревью перепроверить шесть HIGH, отдельно строгий гейт, восстановление при
  потере ответа, перенос, проекции и допустимость одного исполнителя. Выполнение
  продуктовых E2E, legacy, round-trip в работающем сервисе и реальный переход между
  harness относятся к последующей приёмке.
