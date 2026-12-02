# Install Checklist LLM MCP with an agent

Input: the GitHub repository URL supplied by the user. Install release
`v0.1.0-alpha` (`0.1.0a0`). Use local stdio in a trusted, single-user workspace.

1. Detect the OS, shell, workspace and actual MCP client/version. Ask if the
   client or intended configuration scope is ambiguous. Check Python 3.12+,
   Git and `uv` (`python --version`, `git --version`, `uv --version`).
2. Verify that the supplied repository and tag are the intended source. Clone
   with `git clone --branch v0.1.0-alpha <URL>` into a dedicated location; reuse
   a previous clean clone at the same tag. From that clone run
   `uv sync --locked --no-editable` and `uv run --no-sync checklist-llm-mcp --help`.
   If uv is unavailable, create a Python virtual environment and use its
   `python -m pip install .`. Resolve its absolute interpreter path.
3. Use server name `checklist` and launch the interpreter with args
   `["-m", "checklist_llm_mcp", "--project-id", "<project UUID>"]`. Generate a
   UUID once via `python -c "import uuid; print(uuid.uuid4())"` for a new
   workspace. Reuse an existing UUID and data path on reinstall; for an explicit
   data directory, append `--data-dir` and a private absolute path outside Git.
4. Locate the effective config and check for entries at competing scopes.
   OpenCode V2: merge [`examples/opencode.json`](examples/opencode.json) under
   `mcp.servers` in the workspace `opencode.json(c)` (also check `.opencode/`
   and user config). Codex: merge [`examples/codex.toml`](examples/codex.toml)
   into the trusted workspace `.codex/config.toml` or the user's
   `$CODEX_HOME/config.toml` (default `~/.codex/config.toml`). Claude Code: see
   [`examples/claude-code.md`](examples/claude-code.md). For other clients,
   consult their installed version's official stdio docs before editing.
5. Show which file and entry will change and obtain permission where needed,
   especially for global config. Back up an existing config privately before
   editing. Preserve other servers, settings and comments. If the correct
   entry already exists, skip the write; if it differs, check ownership and
   update it in place after approval. Do not duplicate the entry, delete an
   unrelated server or print credentials. Validate the resulting syntax.
6. Check the client connection (`opencode mcp list`, Codex `/mcp`, or
   `claude mcp list`). Verify the MCP catalog exposes eight `checklist_*` tools
   (the host may namespace them). Call `checklist_llm` with `{"action":"resume"}`
   from the client. A valid project revision and an empty catalog of saved
   checklists are fine for a new project. Client status alone does not prove a
   tool call. If the model or permissions prevent the call, report that
   separately; do not create or reset real checklists to test connectivity.
7. Report package version, config scope/entry, detected tools, actual resume
   result and any unverified step. Provide the project UUID to the user and
   suggest: “Use Checklist LLM to carry out this task and return the Markdown
   report.”
