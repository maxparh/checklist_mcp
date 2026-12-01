# Streamable HTTP

Задайте `CHECKLIST_LLM_MCP_HTTP_TOKEN` в окружении сервера: используйте
случайный bearer-токен длиной не менее 24 символов. Затем запустите:

```shell
checklist-llm-mcp --project-id <uuid> --data-dir <private-directory> serve --transport http
```

MCP-клиент подключается к `http://127.0.0.1:8000/mcp` с заголовком
`Authorization: Bearer <token>`. Сервер обслуживает один настроенный проект,
работает без серверных MCP-сессий и сохраняет состояние в SQLite.
`GET /health` не требует токена и возвращает только статус. Проверка
`Host` и присутствующего `Origin` применяется также к `/health`.

Для внешней привязки требуются `--allow-remote` и точный `--allowed-host`
(включая порт, если он присутствует в заголовке); `--allowed-origin` задаёт
допустимые Origin. Настройте TLS на доверенном обратном прокси. Повторите
флаги allowlist, если нужно несколько допустимых значений.
