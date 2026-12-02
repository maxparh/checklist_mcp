# Checklist LLM MCP v0.1.0-alpha

The first experimental release adds persistent checklists to MCP-capable
agents. Plan tasks with acceptance criteria, track methods and evidence, resume
work across sessions and export a Markdown report after required tasks pass
the completion gate.

**Install:** Clone this repository at `v0.1.0-alpha`, run
`uv sync --locked --no-editable`, and follow the OpenCode V2 or Codex setup in
the README. Python 3.12+ is required. The package version is `0.1.0a0`.

**Verified:** Windows / Python 3.14, installed wheel over real MCP stdio:
eight tools, three tasks, progress persisted after restart, successful
finalization and Markdown export. Separately, OpenCode V2.4.3 CLI with
`opencode/deepseek-v4.1-flash-free` completed and exported one synthetic
three-task checklist in one session. Codex was checked earlier by direct
RPC only. OpenCode Desktop and model-driven cross-session recovery remain
unverified.

**Known limitations:** Use local stdio in a trusted single-user environment.
The server does not validate Windows storage ACLs; public HTTP deployment
is unsuitable for this alpha. Active and older reports may omit task
descriptions. New finalized reports include them. Snapshot replay after
`reopen` was corrected and regression-tested.

**Next:** Windows ACL validation, more cross-client and model-driven testing,
and broader coverage of export/import and historical report behavior.
