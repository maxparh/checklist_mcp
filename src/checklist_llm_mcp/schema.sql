CREATE TABLE checklist (
    id TEXT NOT NULL PRIMARY KEY,
    goal TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('draft','active','completed','abandoned')),
    revision INTEGER NOT NULL CHECK (revision >= 1),
    next_task_seq INTEGER NOT NULL CHECK (next_task_seq >= 1),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    activated_at TEXT,
    closed_at TEXT,
    close_reason TEXT,
    summary TEXT,
    render_version INTEGER,
    report_hash TEXT,
    CHECK (status <> 'completed' OR
           (closed_at IS NOT NULL AND render_version IS NOT NULL AND report_hash IS NOT NULL))
);
CREATE UNIQUE INDEX one_open_checklist ON checklist((1))
    WHERE status IN ('draft','active');

CREATE TABLE project_state (
    singleton INTEGER NOT NULL PRIMARY KEY CHECK (singleton = 1),
    project_id TEXT NOT NULL UNIQUE,
    project_revision INTEGER NOT NULL CHECK (project_revision >= 0),
    open_checklist_id TEXT REFERENCES checklist(id)
);

CREATE TABLE task (
    checklist_id TEXT NOT NULL REFERENCES checklist(id),
    id TEXT NOT NULL,
    position INTEGER NOT NULL CHECK (position >= 1),
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('pending','in_progress','blocked','completed','failed','skipped')),
    priority TEXT NOT NULL CHECK (priority IN ('low','medium','high','critical')),
    required INTEGER NOT NULL CHECK (required IN (0,1)),
    acceptance_json TEXT NOT NULL,
    depends_json TEXT NOT NULL,
    method TEXT,
    result TEXT,
    evidence_json TEXT NOT NULL DEFAULT '[]',
    reason TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT,
    PRIMARY KEY (checklist_id, id),
    UNIQUE (checklist_id, position),
    CHECK (required = 0 OR status <> 'skipped')
);
CREATE UNIQUE INDEX one_in_progress ON task(checklist_id) WHERE status = 'in_progress';

CREATE TABLE event (
    checklist_id TEXT NOT NULL REFERENCES checklist(id),
    seq INTEGER NOT NULL CHECK (seq >= 1),
    kind TEXT NOT NULL,
    at TEXT NOT NULL,
    delta_json TEXT NOT NULL,
    state_hash TEXT NOT NULL,
    PRIMARY KEY (checklist_id, seq)
);

CREATE TABLE receipt (
    scope TEXT NOT NULL CHECK (scope = 'project' OR length(scope) = 36),
    tool TEXT NOT NULL,
    request_id TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    response_json TEXT NOT NULL,
    PRIMARY KEY (scope, tool, request_id)
);

PRAGMA user_version = 1;
