# Checklist LLM MCP

[Русский](README.ru.md) · [Install with an agent](AGENT_INSTALL.md)

**Experimental alpha `v0.1.0-alpha` (Python package `0.1.0a0`).**
Give a tool-capable agent a checklist it can keep across sessions. This local MCP
server stores tasks, statuses, methods and evidence in SQLite. It checks that
required work is complete before closing the checklist and can export a Markdown
report. The agent still plans and performs the work; the server does not run an LLM.

## Quick start

Use Python 3.12 or newer, Git, [uv](https://docs.astral.sh/uv/) and an MCP client
that supports local stdio. Replace `OWNER/REPOSITORY` with the published GitHub
repository. The following commands assume the release tag exists:

```sh
git clone --branch v0.1.0-alpha https://github.com/OWNER/REPOSITORY.git
cd REPOSITORY
uv sync --locked --no-editable
uv run --no-sync checklist-llm-mcp --help
uv run --no-sync python -c "import sys,uuid; print(sys.executable); print(uuid.uuid4())"
```

Keep the absolute Python path and choose a new project UUID for each workspace.
Replace the example path and UUID below. On Linux/macOS the interpreter is
typically `.venv/bin/python`; on Windows, `.venv/Scripts/python.exe`.

**OpenCode V2:** merge into the workspace's `opencode.json(c)` under `mcp.servers`.
From that workspace run `opencode mcp list`; use `/reload` if needed.

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "servers": {
      "checklist": {
        "type": "local",
        "command": ["C:/path/to/venv/Scripts/python.exe", "-m", "checklist_llm_mcp", "--project-id", "00000000-0000-4000-8000-000000000001"]
      }
    }
  }
}
```

**Codex:** merge into `~/.codex/config.toml` (or `.codex/config.toml` in a trusted
workspace). Start a new session and check `/mcp`.

```toml
[mcp_servers.checklist]
command = "C:/path/to/venv/Scripts/python.exe"
args = ["-m", "checklist_llm_mcp", "--project-id", "00000000-0000-4000-8000-000000000001"]
startup_timeout_sec = 20
```

Then ask:

> Use Checklist LLM to audit the sample data, document the findings, and verify
> the result. Show checklist progress as you work and return the final Markdown
> report and checklist ID.

The [agent workflow](docs/usage/agent.md) is portable across clients. A final
report can look like this ([actual stdio export](examples/alpha-smoke-report.md)):

```markdown
- [x] T-001 — Verify inventory
  - Status: completed

        Method: 'Read fixture and compare its content to the expected label'
```

## Resume in a new session

Use the **same project UUID and data directory**. Ask the agent to resume the
saved checklist (provide its ID if known) before creating another one. The
server stores `projects/<UUID>/checklist.sqlite3` under its platform-specific
user data directory. `--data-dir` or `CHECKLIST_DATA_DIR` sets an explicit
location. Keep any actual data outside the repository.

## MCP tools

| Tool | Purpose |
|---|---|
| `checklist_llm` | Resume, initialize, activate, replan, abandon or import |
| `checklist_next` | Find current or ready work and blockers |
| `checklist_get` | Read progress, task details or events |
| `checklist_update` | Start with a method, block or reopen |
| `checklist_complete` | Record outcome, result and evidence |
| `checklist_add` | Add tasks to an open checklist |
| `checklist_finalize` | Close once completion criteria are met |
| `checklist_export` | Get Markdown, JSON snapshot or JSONL events |

## Compatibility and limitations

| Client | Status |
|---|---|
| FastMCP stdio client | Tested: full lifecycle on Windows / Python 3.14 |
| OpenCode V2 CLI | Partially tested: one synthetic model-driven run completed 3/3 and exported Markdown |
| Codex | Partially tested: earlier app-server listing and direct `resume`; model lifecycle unverified |
| Claude Code | Experimental: documented stdio setup, untested here |
| OpenCode Desktop, DeepSeek Harness, Hermes Agent, Pi Coding Agent | Not tested |

Model support depends on tool calling and client permissions. The server
enforces its completion gate; it cannot force an agent to use the tools.
See the [Claude Code example](examples/claude-code.md) and
[other client examples](examples/other-clients.md).
Use local stdio in a trusted single-user environment. Windows storage ACLs
are not verified by the server; use a private user-owned directory. Do not
deploy the experimental Streamable HTTP endpoint publicly. Reports finalized
by this alpha include task descriptions; active and older reports may omit
them. Keep your original exports if you need historical reports.

## Alternative installs

From the published tag (no PyPI release required):

```sh
uv tool install --from "git+https://github.com/OWNER/REPOSITORY.git@v0.1.0-alpha" checklist-llm-mcp
uvx --from "git+https://github.com/OWNER/REPOSITORY.git@v0.1.0-alpha" checklist-llm-mcp --help
python -m pip install "git+https://github.com/OWNER/REPOSITORY.git@v0.1.0-alpha"
```

Use a virtual environment for pip; in a local clone, `python -m pip install .`
also works. With `uv tool install`, configure the absolute `checklist-llm-mcp`
executable from `uv tool dir --bin`, omit `-m checklist_llm_mcp`, and retain the
project flags.

## Troubleshooting, update and removal

- **Cannot connect:** run the configured interpreter with `-m checklist_llm_mcp
  --help`, check the absolute path and config scope, and check workspace trust
  and tool permissions. A stdio server without `--help` waits for MCP input.
- **Empty checklist list:** compare `--project-id`, data directory and OS user
  with the previous session. For diagnostics, see [`doctor`](docs/usage/doctor.md).
- **Revision conflict:** read current state before retrying. Do not change
  the arguments of a retry that reuses its original request ID.
- **Update:** back up your project data while the server is stopped. Check out
  the desired tag and rerun `uv sync --locked --no-editable`, or reinstall from
  the new pinned Git ref.
- **Remove:** delete only the checklist MCP entry and uninstall with
  `uv tool uninstall checklist-llm-mcp` or `python -m pip uninstall checklist-llm-mcp`
  in the installation environment. For a dedicated clone, its virtual
  environment can be removed separately. Checklist data is separate.

## License

See `LICENSE` if present in the published repository. No license grant is
included in this release candidate; the owner must authorize licensing before
public open-source distribution.
