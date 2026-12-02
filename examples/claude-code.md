# Claude Code (experimental, not run)

From the intended workspace, replace the path and sample project UUID:

```sh
claude mcp add --transport stdio --scope local checklist -- "/absolute/path/to/venv/bin/python" -m checklist_llm_mcp --project-id 00000000-0000-4000-8000-000000000001
claude mcp list
```

On Windows use the absolute `.venv/Scripts/python.exe` path. See
[Claude Code MCP documentation](https://code.claude.com/docs/en/mcp).
