# Стратегия тестирования

- Версия: 1.0 (этап Architect)
- Дата: 2026-12-01
- Связанные: [PROJECT §8](PROJECT.md), [MCP_API §11](MCP_API.md), [IMPLEMENTATION_PLAN](IMPLEMENTATION_PLAN.md)

Принципы: тестируем контракт, а не реализацию; золотые файлы для схем/отчётов; реальные процессы для
stdio/HTTP; воспроизводимые стресс-тесты; никаких сетевых вызовов и секретов.

---

## 1. Пирамида тестов

```mermaid
flowchart TB
    E2E["E2E (~10%)<br/>stdio subprocess, HTTP uvicorn,<br/>перезапуск, два процесса"]
    CTR["Contract (~15%)<br/>tools/list, схемы, structured, ошибки, ресурсы, инструкции"]
    SVC["Service (~30%)<br/>сценарии, правила, транзакции, проекции"]
    UNIT["Unit (~40%)<br/>domain: переходы, planner, report, paths, slugify"]
    ARCH["Architecture (~5%)<br/>импорты, размер схем, запреты"]
    UNIT --> SVC --> CTR --> E2E
    ARCH -.-> UNIT
```

## 2. Каталог тестов

| Каталог | Что проверяет | Инструменты |
|---------|---------------|-------------|
| `tests/unit/domain/` | матрица переходов (все 36 ячеек), валидации полей, planner (волна/блокеры/done), waiver, report-рендер, state_hash | pytest |
| `tests/unit/storage/` | paths/slugify (E5-кейсы), атомарная запись + Windows fallback, миграции | pytest, monkeypatch |
| `tests/service/` | сценарии `checklist_service`/`task_service`/`finalize_service`/`export_service`, события, ревизии, идемпотентность | pytest |
| `tests/contract/` | `tools/list` (8), схемы vs golden, `$ref`/union, `structuredContent==text`, коды ошибок, `instructions`, бюджет токенов, ресурсы | FastMCP `Client` in-memory (E1) |
| `tests/e2e/` | stdio через `PythonStdioTransport`; перезапуск процесса; HTTP через uvicorn; импорт/экспорт; полный workflow AC-01 | FastMCP Client, subprocess |
| `tests/concurrency/` | 16 потоков × 50 и 8 процессов × 25 (E2); конкурентные `complete` с ревизией | threads, subprocess |
| `tests/security/` | HTTP 401/403/Origin (E4), stdout purity, path traversal, лимиты | httpx, uvicorn |
| `tests/architecture/` | `domain/`, `services/`, `storage/` не импортируют `fastmcp`/`mcp`; нет `subprocess`/`eval` в `src`; нет `requests`/`httpx` в `src` | ast-парсинг |

## 3. Уровни и критерии

| Уровень | Критерий прохождения | Гейт |
|---------|----------------------|------|
| Unit | 100% ветвей матрицы переходов; покрытие `domain/` ≥ 95% | CI |
| Service | все правила FR-01…FR-21; покрытие `services/` ≥ 90% | CI |
| Contract | golden-снапшоты; бюджет NFR-05; ошибки `E_*` | CI |
| E2E | AC-01…AC-04, AC-08, AC-10, AC-12 | CI (ubuntu/windows) |
| Security | таблица 401/403; stdout только JSON-RPC | CI |
| Concurrency | 0 потерянных обновлений, `integrity_check=ok` | CI (повтор 3 раза) |
| Architecture | 0 импортов фреймворка в ядре | CI |

Общее покрытие `src/` ≥ 85% (NFR-11).

## 4. Cенарные тесты (ключевые)

1. **Happy path** (AC-01): init → next → update(in_progress) → complete(evidence) × N → finalize; отчёт содержит все методы.
2. **Гейт финализации** (AC-02): три варианта: pending required, failed required, completed без evidence → `E_FINALIZE`/`E_EVIDENCE`; чек-лист остаётся `active`.
3. **Зависимости**: complete задачи с незакрытой зависимостью → `E_DEPENDENCY`; цикл в плане → `E_INPUT`.
4. **Waiver**: skipped required без причины → ошибка; с причиной → finalize успешен; waiver в отчёте.
5. **Перезапуск** (AC-03): init в процессе A → завершить процесс → новый процесс → `resume` → тот же revision.
6. **Конкурентность** (AC-04): два процесса завершают разные задачи одновременно → оба applied, revision +2, нет потерь.
7. **Конфликт ревизии**: `expect_revision` устарел → `E_CONFLICT` + актуальный снимок.
8. **Markdown**: golden-отчёт (нормализация времени) для завершённого и частичного чек-листа.
9. **HTTP**: без токена 401; токен + чужой Origin 403; токен + разрешённый Origin + `_meta 2026-07-28` → ok;
   handshake-era клиент (если SDK умеет `mode="legacy"`) → ok.
10. **Импорт/экспорт** (AC-08): round-trip в другой `data_dir`, сохранение истории, `E_SCHEMA` при неверной версии.

## 5. Golden-файлы

- `tests/contract/snapshots/tools.json` — полный результат `tools/list`.
- `tests/contract/snapshots/schemas/<tool>.json` — входные схемы.
- `tests/fixtures/reports/*.md` — отчёты с плейсхолдерами `<TS>`, `<ID>`.
Обновление — только с ревью и записью в `CHANGELOG.md`.

## 6. CI (GitHub Actions)

```yaml
jobs:
  quality:      # ruff check, ruff format --check, mypy strict
  test:         # pytest -m "not e2e" на ubuntu-3.12/3.13/3.14, windows-3.12/3.14, macos-3.14
  e2e:          # pytest -m e2e на ubuntu + windows
  concurrency:  # pytest -m concurrency (3 повтора)
  package:      # uv build, twine check, install wheel in clean venv, `python -m checklist_llm_mcp --version`
  uvx-smoke:    # uvx --from <built wheel> checklist-llm-mcp + MCP smoke через FastMCP Client
```

Маркеры pytest: `e2e`, `http`, `concurrency`, `slow`, `windows_only`, `posix_only`.

## 7. Ручные/прототипные проверки (Reviewer)

Для каждого harness (Codex, OpenCode, Claude Code, DSH, Hermes, Pi): запуск по конфигурации из
`docs/usage/harness/`, выполнение эталонной задачи «создай чек-лист из 3 задач и выполни», проверка отчёта,
состояния (`STATE`/`report.md`) и поведения `resume`. Результат фиксируется в `docs/COMPATIBILITY.md`
(статус `verified` или ограничение).

## 8. Данные и изоляция

- Каждый тест использует `tmp_path` и `CHECKLIST_LLM_MCP_DATA_DIR` → нет загрязнения пользовательских данных.
- Никаких реальных секретов; HTTP-тесты — эфемерные токены.
- Тесты параллельно запускаются (`pytest-xdist` — опционально) только с изолированными `data_dir`.

## 9. Нефункциональные тесты

| NFR | Тест |
|-----|------|
| NFR-03 | benchmark 1000 задач / 10k событий: `next` < 100 мс p95 (локально; CI с запасом ×5) |
| NFR-04 | размер JSON-ответов (`len(json)`) |
| NFR-05 | суммарный размер схем ≤ бюджета (≈3k оценки) |
| NFR-09 | `pip-audit` и тест импортов |
| NFR-10 | холодный старт stdio ≤ 3 с (e2e таймаут) |
