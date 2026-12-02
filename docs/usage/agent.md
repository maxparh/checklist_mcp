# Workflow for agents

When asked to “use Checklist LLM”:

1. Call `checklist_llm` with `action: resume`. If there is a matching open
   checklist, resume it by ID. If the match is ambiguous, ask which to use.
   Otherwise initialize a plan with short tasks, dependencies and measurable
   acceptance criteria. Use `project_revision` from resume for `init`.
2. Use `checklist_next` and `checklist_get` to find actionable work and review
   its criteria. Start each task via `checklist_update` with the method you
   will use; then perform the work. For a recovered `in_progress` task, inspect
   its method and verify what actually happened before continuing.
3. Record the observed result and evidence (e.g. checks run, output or artifact
   references) via `checklist_complete`. Report blockers honestly. Show
   progress and continue until `checklist_next` reports `done`.
4. For mutations provide a fresh UUID `request_id` and the latest relevant
   revision. Retry an ambiguous delivery with the identical request. On
   `E_CONFLICT`, reread state before any new mutation.
5. Finalize only after the gate opens, export `markdown`, and return the report
   and checklist ID. If work stays open, give the ID and the remaining work so
   it can be resumed with the same project UUID and data directory.
