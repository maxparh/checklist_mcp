# Contributing

Use Python 3.12+ and uv. Run from the repository root:

```sh
uv sync --locked --extra dev --no-editable
uv run --no-sync ruff check src tests
uv run --no-sync ruff format --check src tests
uv run --no-sync mypy
uv run --no-sync pytest -q
uv build
```

Include reproduction steps, OS, Python and MCP client versions with bug reports.
Use synthetic fixtures and omit credentials or real checklist data. Keep core
logic transport-independent and preserve the MCP tool contracts and existing
persisted data. See [SECURITY.md](SECURITY.md) for private reporting.
