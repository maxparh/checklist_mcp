# Готовность Checklist LLM MCP v0.1.0-alpha

**Блокер публичного open-source релиза: владелец не утвердил лицензию.**
Технические критерии локальной Alpha выполнены. Рекомендуемая лицензия — MIT;
этот кандидат не предоставляет прав от имени владельца. Исторический результат
полной приёмки MVP (`REJECTED` на `974cd7c`) сохраняется.

## Проверки

Windows, CPython 3.14.10: `uv sync --locked --extra dev --no-editable`,
`ruff check`, `ruff format --check`, strict `mypy`, `pytest -q` (40 passed,
1 skipped). Проверены сборка wheel/sdist, установка wheel через `uv pip`
и sdist через `pip` в чистые окружения и CLI `--help`. Из распакованного
публичного снимка отдельно проверены `uv sync --locked --no-editable`,
CLI и сборка wheel из sdist. Установка с GitHub пока не проверялась.

- **MCP stdio:** FastMCP Client запустил CLI установленного wheel в
  отдельном временном каталоге и получил восемь инструментов. После
  завершения первой задачи и перезапуска сервер восстановил 1/3 на
  ревизии 3, метод и доказательство; затем завершил 3/3 и экспортировал
  финальный Markdown на ревизии 8. SHA-256 совпал с хэшем финализации:
  `1eadda41575d723bba5b18510d9078bd5528c4c35977a0b5637a8ba617768a56`.
  [Отчёт](examples/alpha-smoke-report.md) · [smoke probe](scripts/smoke_alpha.py).
- **Реальная модель:** OpenCode CLI V2.4.3 и
  `opencode/deepseek-v4.1-flash-free` через Code Mode создали, выполнили и
  финализировали три арифметические задачи в одной сессии. После ошибки JS
  `globalThis` модель повторила шаг с явными UUID. CLI-экспорт из сохранённой
  базы подтвердил хэш финального отчёта:
  `0c043acb323b4bf38c3856032bf5381e4a9e925db8a15b1b2145841a24f5695a`.
  Межсессионный перенос модельного сценария не проверялся. Codex: предыдущий
  прямой RPC, не модельная сессия.

| Дефект | Решение Alpha |
|---|---|
| MVP-REV-001 | Описания включены в новые финальные отчёты (рендер v3); вывод для активных и старые версии рендера оставлены прежними. Общая воспроизводимость исторических отчётов не заявлена. |
| MVP-REV-002 | Отложен: Windows ACL не валидируются. Только доверенная однопользовательская среда, приватный пользовательский каталог, локальный stdio. Не разворачивать HTTP публично. |
| MVP-REV-003 | Replay принимает исходное событие `reopen` с причиной. Добавлен round-trip через экспорт и импорт в другую базу. |

## Публичный снимок и артефакты

Код и документация: `7ea5e905ec4e1728da711292822c92620d3cd2ca`.
В `dist/` подготовлены:

| Файл | SHA-256 |
|---|---|
| `checklist-llm-mcp-v0.1.0-alpha-public.zip` | `b9cb41cff67f7698e757f831bd09d5bd85705b93b63ca39c19402956ca9dde8d` |
| `checklist_llm_mcp-0.1.0a0-py3-none-any.whl` | `f270c80f0654e3d4ab10cb7d504b184a35277e97e689966accae03558a811cd7` |
| `checklist_llm_mcp-0.1.0a0.tar.gz` | `4696ce19009ef3b075e1294922466696feb2ae38fcf6bf1d3fce4b9c6e70a806` |

ZIP содержит `README.md`, `README.ru.md`, `AGENT_INSTALL.md`, `AGENTS.md`,
`CONTRIBUTING.md`, `SECURITY.md`, `CHANGELOG.md`, `RELEASE_NOTES.md`,
`pyproject.toml`, `uv.lock`, `.gitignore`, `.gitattributes`,
`.github/workflows/ci.yml`, `examples/`, `src/`, `tests/`,
`scripts/smoke_alpha.py`, `docs/usage/`, `docs/MCP_API.md`,
`docs/DATA_MODEL.md`, `docs/mcp-tools.schema.json` и
`docs/review/MCP_EXAMPLES.json`.

Проверены список путей снимка, отслеживаемые пути и доступные коммиты
`git rev-list --all`: поиск распространённых форматов токенов, приватных
ключей, inline-учётных данных и персональных абсолютных путей. Обнаружен
синтетический HTTP-токен из теста; признаков реальных секретов в публичном
наборе не найдено. Поиск по шаблонам не гарантирует обнаружение всех секретов.
В ZIP нет `.git`, `.handoff/`, локальных конфигураций, баз, журналов,
виртуальных окружений или сборок. Внутреннюю ветку `main` не публиковать:
владелец начнёт публичную историю с проверенного снимка.

## Действия владельца

1. Распаковать публичный ZIP в новый каталог. Утвердить лицензию и добавить
   `LICENSE`; согласовать метаданные пакета и тексты README с этой лицензией.
2. Собрать предназначенные для публикации артефакты командой `uv build` из
   нового каталога; использовать wheel и sdist этой окончательной сборки.
3. Создать пустой GitHub-репозиторий. В распакованном каталоге выполнить
   `git init -b main`, `git add .`, проверить `git diff --cached --stat` и
   `git diff --cached --check`, затем выполнить
   `git commit -m "Release Checklist LLM MCP v0.1.0-alpha"`.
   Добавить новый remote через `git remote add origin <реальный URL>`,
   создать тег `git tag -a v0.1.0-alpha -m "Checklist LLM MCP v0.1.0-alpha"`
   и выполнить `git push -u origin main` и `git push origin v0.1.0-alpha`
   из этого каталога.
4. Создать GitHub **pre-release** с названием **Checklist LLM MCP v0.1.0-alpha**,
   текстом из [RELEASE_NOTES.md](RELEASE_NOTES.md) и приложить новые wheel и
   sdist. Проверить `git clone --branch v0.1.0-alpha <реальный URL>` и
   `uv sync --locked --no-editable` с опубликованного тега.
