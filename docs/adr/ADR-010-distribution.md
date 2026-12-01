# ADR-010: Распространение пакета (uv/uvx) и конфигурации harness

> **Superseded:** [ADR-011](ADR-011-architecture-review-revision.md), п. 8. Сохранено для истории.

- Статус: accepted
- Дата: 2026-12-01
- Роль: Architect

## Контекст

Целевые harness запускают stdio-сервер командой из своей конфигурации. Форматы различаются
подтверждённо (см. `docs/COMPATIBILITY.md` §3–§8):

| Harness | Где конфиг | Формат | Ключ запуска stdio |
|---------|------------|--------|--------------------|
| Codex | `~/.codex/config.toml` или `.codex/config.toml` | TOML `[mcp_servers.<name>]` | `command`, `args`, `env`, `cwd` |
| OpenCode | `opencode.jsonc` (global/project) | JSONC `mcp.servers.<name>` | `type: "local"`, `command: [...]`, `environment` |
| Claude Code | `claude mcp add`, `.mcp.json`, `~/.claude.json` | CLI/JSON `mcpServers` | `command`, `args`, `env` |
| DSH | `cordis.patch.yml` профиля | YAML `@deepseek-ai/dsh-mcp-client` | `transport: stdio`, `command`, `args`, `env` |
| Hermes | `~/.hermes/config.yaml` | YAML `mcp_servers.<name>` | `command`, `args`, `env` |
| Pi | `~/.pi/agent/mcp.json`, `.pi/mcp.json` | JSON `mcpServers` | `command`, `args`, `env`, `exposure` |

Общие черты: stdio (`command`+`args`+`env`) принимается всеми; Streamable HTTP (`url`) — всеми, но с
разной аутентификацией (OAuth vs. статический заголовок/токен). Формат `mcpServers` используется
Claude Code (как `add-json`-объект), Pi и частично Codex (плагины).

`fastmcp install` поддерживает `claude-code`, `claude-desktop`, `cursor`, `gemini-cli`, `goose`,
`mcp-json`, `stdio` — **прямой поддержки Codex/OpenCode/DSH/Hermes/Pi нет**.

## Решение

1. **Публикация пакета в PyPI** как `checklist-llm-mcp` (distribution) с модулем `checklist_llm_mcp`
   и entry point `checklist-llm-mcp = checklist_llm_mcp.__main__:main`.
2. **Рекомендуемый запуск (uvx):**
   - uv: `uvx checklist-llm-mcp@0.1.0`
   - без uv: `python -m checklist_llm_mcp` (после `pipx install checklist-llm-mcp` или `pip install`)
3. **Конфигурационные сниппеты** — в `docs/usage/harness/*.md` и `examples/harness/` (создаёт Developer),
   каждая с вариантами «uvx» и «python». Никаких секретов в примерах.
4. **Собственный CLI** `checklist-llm-mcp` с подкомандами:
   - `serve` (по умолчанию: stdio),
   - `serve --http --host 127.0.0.1 --port 8765` (Streamable HTTP),
   - `doctor` (integrity_check, пересборка проекций, версия схемы, путь данных),
   - `config <harness> [--print|--write]` — генерирует сниппет конфигурации для шести harness
     (это наша «универсальная установка», закрывает отсутствие `fastmcp install` для Codex/OpenCode/DSH/Hermes/Pi),
   - `export/import` (делегируют доменному сервису), `version`.
5. **Совместимость с `fastmcp install`:** при желании пользователь может использовать `fastmcp install claude-code <entry> --with checklist-llm-mcp`.
   Дополнительно Developer кладёт `fastmcp.json` (поддержка конфигурации проекта FastMCP).
6. **`uv.lock` коммитится**; CI проверяет `uv lock --check`.
7. Версии: 0.x до стабилизации контракта; SemVer; изменение схемы данных → миграции + увеличение
   `schema_version`; изменение контракта инструментов — в `CHANGELOG.md`.
8. Публикация в PyPI и GitHub — **только с явного согласия владельца** (сейчас запрещено; см. AGENTS.md §5).

## Последствия

- Пользователь получает почти идентичную команду во всех harness — различие только в формате файла.
- Сниппеты для Codex/OpenCode/DSH/Hermes/Pi обязаны проходить проверку Reviewer в реальных harness
  (статус `verified`), иначе остаются `documented`.
- Дополнительные зависимости CLI: `cyclopts` недоступен напрямую — используется `argparse` из stdlib (без
  новых зависимостей) или `cyclopts` через FastMCP (не импортируется напрямую).

## Источники

- https://gofastmcp.com/docs/cli/install-mcp (поддерживаемые клиенты, mcp-json/stdio)
- https://gofastmcp.com/docs/deployment/server-configuration (fastmcp.json)
- Ссылки harness — `docs/COMPATIBILITY.md`.
