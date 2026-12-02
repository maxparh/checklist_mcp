# Additional stdio clients — Not tested

Replace the interpreter path and sample UUID with the values from the
[Quick start](../README.md#quick-start). These examples follow upstream
configuration docs; they have not been run with this server.

## Pi Coding Agent

From a trusted workspace ([MCP docs](https://docs.pi.dev/latest/mcp)):

```sh
pi mcp add --local checklist -- "/absolute/path/to/venv/bin/python" -m checklist_llm_mcp --project-id 00000000-0000-4000-8000-000000000001
pi mcp list
```

In Pi, `/mcp` shows tool exposure and connection state.

## Hermes Agent

Merge into `~/.hermes/config.yaml` ([MCP docs](https://github.com/NousResearch/hermes-agent/blob/main/website/docs/user-guide/features/mcp.md)):

```yaml
mcp_servers:
  checklist:
    command: "/absolute/path/to/venv/bin/python"
    args: ["-m", "checklist_llm_mcp", "--project-id", "00000000-0000-4000-8000-000000000001"]
```

## DeepSeek Harness

Add a plugin entry in the desired profile's Cordis scope
([client configuration](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/mcp/mcp-client/README.md#use-this-package)):

```yaml
- id: mcp-checklist
  name: '@deepseek-ai/dsh-mcp-client'
  config:
    serverName: checklist
    transport: stdio
    command: "/absolute/path/to/venv/bin/python"
    args: ["-m", "checklist_llm_mcp", "--project-id", "00000000-0000-4000-8000-000000000001"]
```
