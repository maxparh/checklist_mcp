# ADR-007: Доставка инструкций агенту — серверные `instructions` + ресурс-политика

> Редакция 02: нормативный текст и порядок `start` перед внешней работой — [MCP_API §10](../MCP_API.md#10-инструкции). Старые примеры ниже исторические.

- Статус: accepted
- Дата: 2026-12-01
- Роль: Architect

## Контекст

MCP-сервер не управляет циклом генерации. Чтобы агент действительно создавал чек-лист, выполнял задачи
по одной и вызывал `finalize` только после проверки, сервер должен **донести правила поведения**.
Механизмы различаются по harness:

| Механизм | Кто поддерживает (документировано) |
|----------|-------------------------------------|
| `instructions` сервера | Codex (явно использует, рекомендует ≤ 512 символов в первом абзаце), OpenCode (`<mcp_instructions>` в системном промпте), Hermes (server instructions в системный промпт), DSH (`maxInstructionBytes` 32 768, литеральный текст), Pi (`describeNamespace`/описание сервера) |
| Resources | Все шесть читают ресурсы (Claude Code — `/mcp` + `ListMcpResourcesTool`; Codex — не документировано, требует прототипа) |
| Skills over MCP (SEP-2640) | Не подтверждено ни в одном из шести harness |
| Внешние подсказки (AGENTS.md, хуки, команды) | Codex (AGENTS.md), Claude Code (хуки/`CLAUDE.md`), OpenCode (AGENTS.md/команды), Hermes (скиллы), DSH (заготовки промпта), Pi (скиллы) — нестандартные, только документация |

Требования ориентированы на **стандартный MCP** и на малые модели. Нельзя предполагать, что агент прочитает
ресурс до начала работы (он читает его только при желании или по подсказке), но `instructions` получают все
клиенты в фазе инициализации.

## Решение

1. **Основной канал — `instructions`** сервера (`FastMCP(instructions=...)`, E1: доставлено без искажений).
   Структура:
   - абзац 1 (≤ 512 символов, самодостаточный): назначение + цикл `checklist_llm(init) → checklist_next →
     … работа … → checklist_update/checklist_complete → checklist_finalize`, правило «нельзя
     сообщать об успехе без `finalize`»;
   - абзац 2: правила статусов и доказательств (кратко);
   - последняя строка: «Полная политика: read resource `checklist://policies/agent-policy`».
2. **Вторичный канал — ресурс** `checklist://policies/agent-policy` (Markdown): полный свод правил, примеры
   вызовов для малых моделей, чек-лист «что делать при ошибках E_*». Ресурс читается по ЖЕЛАНИЮ агента.
3. **Встроенные подсказки в ответах**: каждый ответ `checklist_next` содержит `next_hint` (одно предложение:
   какой инструмент вызвать и с какими обязательными аргументами). Это компенсирует слабое следование
   длинным инструкциям.
4. **Жёсткие гарантии — на сервере, а не в промпте.** Гейт `finalize`, проверки доказательств и зависимостей
   работают независимо от того, прочитал ли агент инструкции.
5. **Skills over MCP не реализуется в MVP** (`proposed` в ADR-002). Developer оставляет задел: `skill://checklist-llm/SKILL.md`
   как обычный ресурс (E1: читается без расширения) — опционально, только если не влияет на бюджет.

## Последствия

- Агент может работать без чтения ресурса — инструкции первичны.
- Тест контракта проверяет длину первого абзаца `instructions` и наличие `next_hint` в каждом ответе `next`.
- При появлении поддержки Skills в harness — отдельный ADR о включении расширения.

## Источники

- https://developers.openai.com/codex/mcp («Server instructions … Keep the first 512 characters self-contained»)
- https://opencode.ai/docs/mcp-servers (Server instructions → `<mcp_instructions>`)
- https://github.com/NousResearch/hermes-agent/blob/main/website/docs/user-guide/features/mcp.md
- https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/mcp/mcp-client/README.md
- https://docs.pi.dev/latest/mcp
- https://code.claude.com/docs/en/mcp
- E1: `instructions_match=true` через in-memory и stdio.
