# Checklist — Checklist LLM MCP

Живой чек-лист проекта. Машиночитаемая версия — `.handoff/STATE.json` (источник достоверности).
Обозначения статуса: `[ ]` todo · `[~]` in_progress · `[x]` done · `[!]` blocked · `[-]` deferred (с обоснованием).

Последнее обновление: 2026-12-02 (Alpha)

## Alpha v0.1.0-alpha

- [x] Сборка и установка wheel/sdist; регрессия Windows / Python 3.14.
- [x] Stdio: восемь инструментов, восстановление 1/3, финал 3/3 и Markdown.
- [x] Отдельный синтетический прогон с моделью OpenCode CLI.
- [x] Публичная документация, примеры и проверенный снимок файлов.
- [!] Публикация: решение владельца о лицензии.
  См. [RELEASE_READINESS.md](../RELEASE_READINESS.md).

---

## Этап 1 — Architect (завершён)

| ID | Задача | Статус | Артефакт / доказательство |
|----|--------|--------|---------------------------|
| T-A-00 | Инициализация директории и артефактов передачи | [x] | `AGENTS.md`, `.gitignore`, `.gitattributes` |
| T-A-01 | Исследование спецификации MCP (2026-07-28 и предыдущие ревизии) | [x] | `docs/COMPATIBILITY.md` §1, `ADR-002` |
| T-A-02 | Исследование документации FastMCP 4 | [x] | `docs/COMPATIBILITY.md` §2, `ADR-003` |
| T-A-03 | Исследование шести целевых harness | [x] | `docs/COMPATIBILITY.md` §3–§8 |
| T-A-04 | Матрица совместимости harness × возможности | [x] | `docs/COMPATIBILITY.md` §9 |
| T-A-05 | Функциональные требования | [x] | `docs/PROJECT.md` §4 |
| T-A-06 | Нефункциональные требования | [x] | `docs/PROJECT.md` §5 |
| T-A-07 | Границы MVP / out of scope | [x] | `docs/PROJECT.md` §6 |
| T-A-08 | Выбор версий технологий с обоснованием | [x] | `docs/PROJECT.md` §7, `ADR-001` |
| T-A-09 | Модульная архитектура + Mermaid-диаграммы | [x] | `docs/ARCHITECTURE.md` (7 диаграмм, все валидны) |
| T-A-10 | Структура Python-пакета | [x] | `docs/ARCHITECTURE.md` §5 |
| T-A-11 | Модель данных | [x] | `docs/DATA_MODEL.md` |
| T-A-12 | Жизненный цикл чек-листа | [x] | `docs/ARCHITECTURE.md` §6.1, `docs/DATA_MODEL.md` §3 |
| T-A-13 | Жизненный цикл задач | [x] | `docs/ARCHITECTURE.md` §6.2, `docs/DATA_MODEL.md` §4 |
| T-A-14 | MCP Tools и JSON Schema | [x] | `docs/MCP_API.md`, `ADR-005` |
| T-A-15 | Механизм хранения | [x] | `ADR-004`, `ADR-006` |
| T-A-16 | Восстановление и перенос состояния | [x] | `docs/ARCHITECTURE.md` §7.4, `docs/MCP_API.md` |
| T-A-17 | Markdown-отчётность | [x] | `ADR-008` |
| T-A-18 | Обработка ошибок | [x] | `docs/ARCHITECTURE.md` §9, `docs/MCP_API.md` §0 |
| T-A-19 | Конкурентный доступ | [x] | `ADR-006` (эксперимент E2) |
| T-A-20 | Безопасность файловых операций и HTTP | [x] | `ADR-009` (эксперименты E4, E5) |
| T-A-21 | Стратегия распространения uv/uvx | [x] | `ADR-010`, `docs/COMPATIBILITY.md` §10 |
| T-A-22 | Стратегия тестирования | [x] | `docs/TEST_STRATEGY.md` |
| T-A-23 | Подробный план реализации | [x] | `docs/IMPLEMENTATION_PLAN.md` (D-01…D-17) |
| T-A-24 | Критерии приёмки | [x] | `docs/PROJECT.md` §8 (AC-01…AC-12) |
| T-A-25 | Архитектурные эксперименты E1–E5 | [x] | `tmp/research/`, `docs/COMPATIBILITY.md` §11 |
| T-A-26 | Отчёт для Developer и передача состояния | [x] | `.handoff/reports/01-architect.md`, `.handoff/HANDOFF.md` |

---

## Этап 1b — Architecture Review

- [x] T-AR-01 Инвентаризация Git, документов, доказательств и официальных источников — `WORKLOG.md`.
- [x] T-AR-02 Трассировка, архитектура/API, хранение/безопасность, 12 сценариев, план и тесты — `docs/review/`.
- [x] T-AR-03 Проверка документов, решение **REJECTED** и передача Architect — `reports/01b-architecture-review.md`.

## Этап 1d — Architecture Review, итерация 2 (завершён)

- [x] T-AR2-01 Сверить базис, handoff и Git; контрольная сверка подтвердила отсутствие редакции 02 (ARCH-REV-011).
- [x] T-AR2-02 Верифицировать десять замечаний; повторить пять walkthrough и эксперимент с DDL.
- [x] T-AR2-03 Сравнить 12 оценок; решение **REJECTED**, передача Architect — `reports/01d-architecture-review.md`.

## Восстановление архитектуры — Architect

- [x] T-AR3-01 Диагностика Git и артефактов, воспроизведение исходной ошибки DDL, проверка и список кандидатов в базис — `.handoff/WORKLOG.md`.
- [x] Первый локальный baseline-коммит `f832ba59a0ed0741b23af8f2a40bb79ff70a9441`.
- [x] T-AR3-02/03 Исправления ARCH-REV-001–010; DDL и JSON Schema проверены — `docs/review/REVISION_CHECKLIST.md`.
- [x] T-AR3-04 ARCH-REV-011 и комплект передачи — `reports/01c-architecture-revision.md`.
- [ ] Независимая архитектурная приёмка редакции 02 (Architecture Reviewer).

## Экспериментальная разработка по разрешению владельца

- [x] T-MVP-01 Stdio, SQLite v1, три задачи, операции и строгая финализация — `src/checklist_llm_mcp/`.
- [x] T-MVP-02 Восстановление в двух режимах MCP, откат, конфиги двух harness и проверка каталога Codex — `reports/02-developer.md`.
- [x] T-MVP-03 Общий чек-лист прочитан в OpenCode CLI с Ollama и в Codex app-server; общий сервис OpenCode провёл финализацию — `reports/02-developer.md`.

## Этап 2 — формальная разработка (ожидает архитектурной приёмки)

- [ ] D-01 Скелет пакета, `pyproject.toml`, CLI, CI, проверка архитектурных импортов — открыт по итогам независимого ревью.
- [ ] D-02 Конфигурация и пути (data_dir, project_id, права и containment)
- [ ] D-03 Модели и перечисления
- [ ] D-04 Правила жизненного цикла задач и чек-листа
- [ ] D-05 Планировщик `next`
- [ ] D-06 Markdown-рендер
- [ ] D-07 Политика агента и `instructions`
- [ ] D-08 SQLite: соединения, миграции, репозиторий
- [ ] D-09 Проекции (report.md, state.json)
- [ ] D-10 ChecklistService (init/resume/replan/import/reset)
- [ ] D-11 TaskService (add/update/complete)
- [ ] D-12 FinalizeGate и экспорт
- [ ] D-13 Оркестрация: компактные снимки и курсоры
- [ ] D-14 Инструменты FastMCP (8) и ресурсы
- [ ] D-15 CLI и HTTP-транспорт
- [ ] D-16 Конфигурации шести harness
- [ ] D-17 E2E и упаковка; отчёт `02-developer.md`

## Этап 3 — Reviewer / Tester

- [ ] R-01 Независимый прогон тестов и линтеров
- [ ] R-02 Проверка на Windows/Linux/macOS (CI)
- [ ] R-03 Прототипная проверка в каждом доступном harness (→ `verified`)
- [ ] R-04 Приёмочные сценарии по `docs/PROJECT.md` §8
- [ ] R-05 Отчёт `03-reviewer.md`

## Этап 4 — Documentator

- [ ] C-01 README (RU/EN)
- [ ] C-02 Гайды подключения для каждого harness
- [ ] C-03 Публикация 0.1.0 (по разрешению владельца)
- [ ] C-04 Отчёт `04-documentator.md`
# Итерация 3 и экспериментальный MVP

- [x] T-REV3-01: редакция 02 принята; D-01 открыт. [Отчёт и доказательства](reports/03-reviewer.md).
- [ ] Окончательная приёмка MVP: исправления из отчёта и [испытания LLM](../docs/review/LLM_ACCEPTANCE_TEST_PLAN.md).
# Developer — текущий чек-лист

- [x] Снять [implementation baseline](../docs/testing/DEVELOPER_TEST_REPORT.md).
- [x] Исправить editable stdio и проверить оба режима с восьмью tools.
- [x] Реализовать replan с запретом удаления обязательств и записью дельты.
- [x] Добавить lock, workflow CI и тест границы импортов; локальная проверка Windows.
- [x] Воспроизвести отказы гейта для обязательной задачи и отмену через reset.
- [ ] Завершить обязательные критерии по [матрице](../docs/testing/MVP_REQUIREMENTS_TRACEABILITY.md).
# Developer Continuation 02

- [x] Блок 1: перенос состояния (`6840b05`, `tests/test_snapshot.py`).
- [~] Блок 2: Markdown и проекции (`0506c2b`, `df433ad`); осталось расширить AC-06.
- [x] Блок 3: Doctor (`df433ad`, `tests/test_doctor.py`).
- [x] Блок 4: Streamable HTTP (`6ee4eef`, `tests/test_http.py`).
- [~] Блок 5: надёжность SQLite и безопасность (`61f13f2`); sidecar-тест пропущен.
- [~] Блок 6: бюджеты (`565da72`); остались wire и p95.
- [~] Блок 7: локальная регрессия 14 passed, 1 skipped; Codex и матрица ОС/Python открыты.
# Финальная стабилизация — READY_FOR_REVIEW

- [x] Сверить базис, открытые критерии и сохранить предыдущие правки.
- [x] AC-06: отказ публикации, старый писатель, процесс до rename, невалидные файлы и восстановление.
- [x] Пути и лимиты: junction, overwrite, HTTP, UTF-8, задачи, снимки и длинный журнал.
- [x] Выполнить локальную регрессию установленного wheel, сборку, Ruff, mypy и lock sync.
- [x] Зафиксировать измерения всех восьми MCP Tools и фактическую матрицу платформ.
- [x] Повторить Codex RPC и подключение OpenCode CLI; зафиксировать неудачную модельную пробу.
- [ ] Reviewer: читаемость AC-06, реальная передача LLM, модельный выбор инструментов и OpenCode Desktop.
- [ ] Reviewer / другое окружение: symlink (пропущен), POSIX-права, реальная Windows sharing violation и остальные пары ОС/Python.

Подтверждения и границы покрытия: [отчёт стабилизации](reports/06-developer-final-stabilization.md).
## Независимая MVP-приёмка 01

- [x] Базис Git и независимый прогон по [12 направлениям](../docs/testing/MVP_ACCEPTANCE_REVIEW.md).
- [x] Критерии и ограничения отмечены в [матрице AC](../docs/testing/MVP_REQUIREMENTS_TRACEABILITY.md).
- [x] Решение REJECTED и три HIGH переданы Developer: [отчёт](reports/07-reviewer-mvp-acceptance.md), [реестр](../docs/testing/MVP_ISSUES.md).
- [ ] Реальные модельные прогоны и двусторонняя передача: [инструкция](../docs/testing/CROSS_HARNESS_TEST_RESULTS.md).
