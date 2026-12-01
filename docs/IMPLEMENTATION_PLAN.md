# План реализации

- Версия: 1.0 (этап Architect)
- Дата: 2026-12-01
- Роль-исполнитель: Developer (после явного перехода; см. `.handoff/HANDOFF.md`)
- Связанные: [ARCHITECTURE](ARCHITECTURE.md) · [MCP_API](MCP_API.md) · [DATA_MODEL](DATA_MODEL.md) ·
  [TEST_STRATEGY](TEST_STRATEGY.md) · [PROJECT §8](PROJECT.md)

Порядок задач — по зависимостям. Каждая задача имеет: цель, артефакты, критерий готовности (DoD) и проверку.
Estimate — ориентировочная трудоёмкость (не обещание сроков).

---

## 0. Принципы реализации

1. Сначала **домен и хранилище без MCP**, затем адаптер FastMCP (ADR-003). Разработка ведётся
   «ядро-first»: все сценарии тестируются без сервера.
2. Контракт инструментов из `docs/MCP_API.md` — источник истины; golden-снапшоты создаются на D-14.
3. Каждая задача заканчивается зелёными `ruff`, `mypy --strict`, целевыми тестами.
4. Изменение контракта/схемы — только через ADR/обновление документа и CHANGELOG.

---

## 1. Задачи

### D-01 Скелет пакета, инструменты, CLI, CI
- **Цель:** рабочий каркас с типизацией и линтом.
- **Артефакты:**
  - `pyproject.toml` (`[project]` с `requires-python=">=3.12"`, зависимости: `fastmcp==4.2.6`, `pydantic>=2.12,<3`,
    `pydantic-settings>=2.7,<3`; dev: pytest, pytest-asyncio, pytest-cov, ruff, mypy; entry point
    `checklist-llm-mcp`; `[tool.ruff]` (line-length 100), `[tool.mypy]` strict);
  - `src/checklist_llm_mcp/{__init__,__main__,config}.py`;
  - `LICENSE` (MIT, проверить лицензии зависимостей), `README.md` (заглушка), `CHANGELOG.md`;
  - `.github/workflows/ci.yml` (quality, test-матрица, package);
  - `scripts/check_architecture.py` (запрет `fastmcp`/`mcp` в `domain/`, `services/`, `storage/`);
  - `fastmcp.json` (конфигурация проекта FastMCP).
- **DoD:** `pip install -e .` работает; `python -m checklist_llm_mcp --version` печатает версию;
  `ruff check`, `mypy src`, `pytest` (пустой) проходят; CI зелёный.
- **Estimate:** 0.5 дня.

### D-02 Конфигурация и пути
- **Цель:** платформенный `data_dir`, `project_key`, slugify, atomic write, `ACTIVE`.
- **Артефакты:** `storage/paths.py`, `config.py` (pydantic-settings: `CHECKLIST_LLM_MCP_DATA_DIR`, `_PROJECT`,
  `_HTTP_TOKEN`, `_LOG_LEVEL`), тесты `tests/unit/storage/test_paths.py` (кейсы E5, включая `..`, `CON`,
  кириллицу, `os.replace` fallback).
- **DoD:** все кейсы E5 покрыты; на Windows fallback записи срабатывает.
- **Estimate:** 0.5 дня.

### D-03 Модели и перечисления
- **Артефакты:** `domain/{models,enums}.py` — Pydantic-модели по `DATA_MODEL.md` §4.1; валидаторы (форматы ID,
  длины, UTC-время с tzinfo).
- **DoD:** unit-тесты валидации; `mypy --strict` проходит.
- **Estimate:** 0.5 дня.

### D-04 Правила жизненного цикла задач и чек-листа
- **Артефакты:** `domain/rules.py` — `can_transition`, `validate_completion(method/result/evidence/waiver)`,
  `check_dependencies`, `validate_plan` (индексы → id, циклы, лимиты), `is_finalizable(snapshot)`; `domain/errors.py`.
- **DoD:** тест-матрица всех 36 ячеек переходов; 100% ветвей покрыто; ошибки с кодами.
- **Estimate:** 1 день.

### D-05 Планировщик `next`
- **Артефакты:** `domain/planner.py` — `compute_wave(tasks, max_tasks)`, `detect_blockers`,
  `overall_status` (`ready|blocked|done|completed`) по алгоритму `DATA_MODEL.md` §4.3.
- **DoD:** тесты: приоритеты, зависимости, волны, `done`, `blocked`; детерминизм (один вход → один выход).
- **Estimate:** 0.5 дня.

### D-06 Markdown-рендер
- **Артефакты:** `domain/report.py` `render_report(snapshot) -> str`; экранирование; golden-фикстуры.
- **DoD:** golden-тест с нормализованными `<TS>`/`<ID>`; отчёт содержит все секции FR-28.
- **Estimate:** 1 день.

### D-07 Политика агента и `instructions`
- **Артефакты:** `domain/policy.py` — `SERVER_INSTRUCTIONS` (первый абзац ≤ 512) и `AGENT_POLICY`.
- **DoD:** тест длины первого абзаца; ручная проверка понятности (подсказки для `profile=local`).
- **Estimate:** 0.5 дня.

### D-08 SQLite: соединения, миграции, репозиторий
- **Артефакты:** `storage/db.py` (WAL, `synchronous=FULL`, `foreign_keys`, `busy_timeout`, thread-local, lock,
  retry), `storage/migrations.py` (SCHEMA_VERSION=1, `user_version`), `storage/repository.py`
  (`init_checklist`, `load_snapshot`, `with_transaction`, `append_event(revision, kind, payload)`).
- **DoD:** тесты: создание БД, повторное открытие, миграция v0→v1, `E_SCHEMA` при будущей версии;
  stress `tests/concurrency/test_threads.py` (16×50) и `test_processes.py` (8×25) с 0 потерями.
- **Estimate:** 1.5 дня.

### D-09 Проекции (report.md, state.json)
- **Артефакты:** `storage/projection.py` — атомарная запись с fallback (ADR-006), `state_hash` (SHA-256
  канонического JSON), `report_hash`, `projection_stale` в ответе сервиса.
- **DoD:** тест на Windows-fallback (`monkeypatch os.replace` → `PermissionError`); сверка хэшей в `doctor`.
- **Estimate:** 0.5 дня.

### D-10 ChecklistService (init/resume/replan/import/reset)
- **Артефакты:** `services/checklist_service.py` — транзакция на операцию, нормализация плана, события,
  обновление `ACTIVE`, ограничения.
- **DoD:** тесты: init с зависимостями по индексам; resume без активного (`found:false`); replan сохраняет
  in_progress; import round-trip; reset.
- **Estimate:** 1 день.

### D-11 TaskService (add/update/complete)
- **Артефакты:** `services/task_service.py`; идемпотентность `client_ref`, повторное `complete`;
  `expect_revision`.
- **DoD:** тесты правил FR-12…FR-17, идемпотентности, `E_CONFLICT`.
- **Estimate:** 1 день.

### D-12 FinalizeGate и экспорт
- **Артефакты:** `services/finalize_service.py` (проверки гейта, отчёт, заморозка), `services/export_service.py`
  (`json`, `markdown`, `jsonl`, лимиты усечения).
- **DoD:** тесты AC-02 (три варианта отказа), `allow_failed`, waiver; экспорт/импорт (AC-08).
- **Estimate:** 1 день.

### D-13 Оркестрация: `WaveSnapshot` и профили
- **Артефакты:** `services/snapshot.py` — сборка ответа по `profile ∈ {default, local}`, `next_hint`,
  размеры ≤ NFR-04.
- **DoD:** тест размера; тест `local`-формата.
- **Estimate:** 0.5 дня.

### D-14 Инструменты FastMCP (8) и ресурсы
- **Артефакты:** `adapters/{mcp_server.py, tool_models.py, errors.py}`; `FastMCP(name, instructions, version,
  mask_error_details=True)`; `ToolAnnotations`; `outputSchema` через return-типизацию; ресурсы
  `checklist://policies/agent-policy` и `checklist://{id}/report|state`.
- **DoD:** `tests/contract/test_tool_list.py` (ровно 8), `test_schema_shape.py` (нет `$ref/anyOf` на корне),
  `test_structured.py`, `test_errors.py`, `test_budget.py`, `test_resources.py`; golden-снапшоты созданы.
- **Зависимости:** D-10…D-13.
- **Estimate:** 1.5 дня.

### D-15 CLI и HTTP-транспорт
- **Артефакты:** `adapters/cli.py` (argparse: `serve [--http --host --port --token-env]`, `doctor`, `config <harness>`,
  `export/import`, `version`), `adapters/http.py` (`StaticTokenVerifier`, `host_origin_protection`,
  `allowed_hosts/origins`, `stateless_http=True`, `/health`).
- **DoD:** `tests/security/test_http_guard.py` (401/403, по образцу E4), `test_stdio_purity.py`, e2e HTTP.
- **Estimate:** 1 день.

### D-16 Конфигурации шести harness
- **Артефакты:** `examples/harness/{codex.toml,opencode.jsonc,claude_code.md,dsh.cordis.patch.yml,hermes.config.yaml,pi.mcp.json}`,
  `docs/usage/harness/*.md`; `checklist-llm-mcp config <harness> --print`.
- **DoD:** сниппеты проходят валидацию форматов (TOML/JSON парсеры в тестах); Reviewer проверяет в реальных
  harness (статус `verified`/ограничение).
- **Estimate:** 1 день + Reviewer.

### D-17 E2E и упаковка
- **Артефакты:** `tests/e2e/test_workflow.py` (AC-01), `test_restart_resume.py` (AC-03), `test_import_export.py`;
  `uv build`, `twine check` в CI.
- **DoD:** AC-01…AC-04, AC-08, AC-10, AC-12 зелёные; отчёт `02-developer.md`.
- **Estimate:** 1 день.

---

## 2. Граф зависимостей задач

```mermaid
flowchart TD
    D01 --> D02 --> D08
    D03 --> D04 --> D05
    D03 --> D08
    D04 --> D10
    D05 --> D13
    D06 --> D12
    D07 --> D14
    D08 --> D09 --> D10 --> D11 --> D12 --> D13 --> D14 --> D15
    D14 --> D16
    D15 --> D17
    D16 --> D17
```

## 3. Рекомендуемый порядок и контрольные точки

| Веха | Задачи | Проверка |
|------|--------|----------|
| M1 Каркас | D-01, D-02 | CI зелёный, CLI `--version` |
| M2 Ядро | D-03…D-07 | unit-тесты, покрытие домена ≥ 95% |
| M3 Хранилище | D-08, D-09 | стресс-тесты E2-эквивалент |
| M4 Сервисы | D-10…D-13 | service-тесты, AC-01/AC-02/AC-08 на сервисном уровне |
| M5 MCP | D-14, D-15 | контрактные и e2e-тесты, AC-04/AC-12 |
| M6 Интеграции | D-16, D-17 | AC-05 (докум.), AC-10 |

Итоговая оценка: ~12–13 инженерных дней для опытного разработчика (без учёта ревью и документации).
Это ориентир для планирования, не контракт.

## 4. Риски и меры

| Риск | Вероятность | Влияние | Мера |
|------|-------------|---------|------|
| FastMCP 4.2.6 меняет API в 4.3 | средняя | среднее | pin exact; контрактные снапшоты; изоляция адаптера |
| `outputSchema` не поддерживается некоторыми клиентами | средняя | низкое | structured + дубль JSON в тексте (E1) |
| Модель не следует инструкциям | высокая | среднее | строгие правила на сервере, `next_hint`, профиль `local` |
| Windows блокировки при атомарной записи | подтверждена | низкое | fallback (E2, ADR-006) |
| Pi без `direct` не видит инструменты | высокая | среднее | конфигурация `exposure:"direct"` в example и docs |
| Размер ответа `get` на больших чек-листах | средняя | низкое | усечение + `next`/`export` |
| Расхождение документации (уровней `documented`) | высокая | среднее | матрица с уровнями; ручная проверка Reviewer |

## 5. Что Developer НЕ делает

- Не меняет контракт инструментов без ADR.
- Не добавляет GUI, LLM-вызовов, OAuth.
- Не публикует пакет и не делает `git push`.
- Не пишет в `docs/` требования/архитектуру (только `docs/usage/*` и отчёт `02-developer.md`).
