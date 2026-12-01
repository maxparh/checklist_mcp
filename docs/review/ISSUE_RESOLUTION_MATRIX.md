# Матрица устранения ARCH-REV-001–011

Статус «исправлено» — заключение Architect о редакции документов. Независимая
верификация остаётся за Architecture Reviewer. История:
[реестр 001–010](ARCHITECTURE_ISSUES.md), [011 и второе ревью](ARCHITECTURE_REVIEW_02.md).

| ID | Первопричина | Исправление и файлы | Проверяемое подтверждение | Статус |
|---|---|---|---|---|
| ARCH-REV-001 · HIGH | Передаваемые агентом waiver, `allow_failed` и удаление required | [Модель §3](../DATA_MODEL.md#3-жизненный-цикл-чек-листа), [API](../MCP_API.md), PROJECT FR-04/07/10–11: строгий гейт, неизменяемые обязательства, reset → abandoned | Walkthrough 3; отрицательные schema-кейсы, AC-02 | Исправлено |
| ARCH-REV-002 · HIGH | Читающий `next` активировал план и предлагал blocked; reopen ломал DAG | [Модель §4](../DATA_MODEL.md#4-задачи), ARCHITECTURE §6 и API §§1/3/5–6: явные переходы, readiness и ограничения потомков | Walkthrough 1/2/4/6; AC-07 | Исправлено |
| ARCH-REV-003 · HIGH | `ACTIVE` вне SQL, slug-коллизии, выбор проекта из клиента | [Модель §§1/3](../DATA_MODEL.md), ARCHITECTURE §7, ADR-011: операторский UUID, единый указатель, список ID, один проект на экземпляр | Walkthrough 7–9; DDL с указателем, отрицательный schema-кейс `project`, AC-03 | Исправлено |
| ARCH-REV-004 · HIGH | Неполные данные снимка, remap и недоступный путь на HTTP-сервере | [Модель §7](../DATA_MODEL.md#7-переносимый-снимок-checklistsnapshot1), [API §8](../MCP_API.md#8-checklist_export): ID/история/квитанции/счётчик/финал, checksum, транзакция, CLI | Walkthrough 12; AC-08 требует полный round-trip и отказ без записей | Исправлено |
| ARCH-REV-005 · HIGH | Ключ batch на каждой строке, неопределённый порядок replay/revision | [Модель §§5–9](../DATA_MODEL.md), ADR-011 и API §0: квитанция на операцию, replay до ревизии, проверка под блокировкой записи, один исполнитель | [Запущенный DDL](BATCH_DDL_RESULT.md), walkthrough 5/7/10, AC-04 | Исправлено |
| ARCH-REV-006 · MEDIUM | Неоднозначные поля, shape профилей, неверные annotations и ошибки | [Схемы](../mcp-tools.schema.json), [примеры](MCP_EXAMPLES.json), API §§0/8–11, ADR-005/011: единый wire-контракт, два ресурса, read-only export | [Schema probe](probe_mcp_schema.py): 9 примеров и 10 отрицательных проверок; runtime wire проверяет D-14 | Исправлено |
| ARCH-REV-007 · MEDIUM | Общие имена файлов и in-place fallback допускали частичный результат | [Архитектура §7](../ARCHITECTURE.md#7-хранилище-и-состояние) и ADR-011: неизменяемые каталоги ревизий, атомарная публикация пары, doctor | Walkthrough 11 и AC-06 (sharing violation, упорядочивание писателей) | Исправлено |
| ARCH-REV-008 · MEDIUM | Evidence трактовалось как путь; не установлены ограничения и границы доверия | [ADR-011](../adr/ADR-011-architecture-review-revision.md), API и модель: приватный каталог, запрет symlink/junction, Host/Origin, ограничения входа, безопасный рендер | Валидация схемы, AC-07/12 и security golden | Исправлено |
| ARCH-REV-009 · MEDIUM | SDK pin перепутан с прототипом; расходились CI, лимиты и приёмка | [Совместимость](../COMPATIBILITY.md), PROJECT, [план](../IMPLEMENTATION_PLAN.md), [тесты](../TEST_STRATEGY.md), ADR-011: диапазон SDK, 3×3, лимит 200, ранний stdio, локальный wheel, статические примеры | Сверка документов; AC-03/04/09/10 и modern/legacy отдельно | Исправлено |
| ARCH-REV-010 · LOW | Старые логи и окружение в `tmp/` недоступны из clone | COMPATIBILITY §11 маркирует временные доказательства; [DDL](BATCH_DDL_RESULT.md) и schema probe лежат вне `tmp/`; условия E1–E5 зафиксированы в исходном ревью | Скрипты запускаются из корня; результатов и окружения `tmp/` в baseline нет | Исправлено |
| ARCH-REV-011 · HIGH | Предыдущий пакет отсутствовал и не было ref для сравнения | Три обязательных артефакта, [чек-лист](REVISION_CHECKLIST.md), Git baseline и revision, handoff | `git diff --name-status` между редакциями; сверка обязательных файлов, статусов и доказательств | Исправлено |

Walkthrough и команды собраны в [редакции 02](ARCHITECTURE_REVISION_02.md).
