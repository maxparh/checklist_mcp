import hashlib
import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from graphlib import CycleError, TopologicalSorter
from importlib.resources import files
from pathlib import Path
from typing import Any
from uuid import uuid4

Object = dict[str, Any]
OPEN = {"draft", "active"}
TERMINAL = {"completed", "failed", "skipped"}
STATUSES = ("pending", "in_progress", "blocked", "completed", "failed", "skipped")
PRIORITIES = ("critical", "high", "medium", "low")
INLINE_LIMIT = 256 * 1024
FILE_LIMIT = 16 * 1024 * 1024


class Failure(Exception):
    def __init__(self, code: str, message: str, **details: Any):
        super().__init__(message)
        self.payload = {"code": code, "message": message, "details": details}


def canonical(value: Any) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def decode(row: sqlite3.Row, *omit: str) -> Object:
    return {
        key: json.loads(value) if key.endswith("_json") else value
        for key, value in dict(row).items()
        if key not in omit
    }


def state(snapshot: Object) -> Object:
    checklist, tasks = snapshot["checklist"], snapshot["tasks"]
    return {
        "checklist_id": checklist["id"],
        "revision": checklist["revision"],
        "status": checklist["status"],
        "counts": {
            status: sum(task["status"] == status for task in tasks)
            for status in STATUSES
        },
    }


def blocking(tasks: list[Object]) -> list[Object]:
    return [
        {"id": task["id"], "status": task["status"]}
        for task in tasks
        if task["status"] not in ({"completed"} if task["required"] else TERMINAL)
    ]


def changes(before: Object | None, after: Object) -> Object | list[Object]:
    if before is None:
        return after
    delta = [
        {
            "entity": "checklist",
            "id": after["checklist"]["id"],
            "before": before["checklist"],
            "after": after["checklist"],
        }
    ]
    old_tasks = {task["id"]: task for task in before["tasks"]}
    for task in after["tasks"]:
        old = old_tasks.pop(task["id"], None)
        if old != task:
            delta.append(
                {"entity": "task", "id": task["id"], "before": old, "after": task}
            )
    delta.extend(
        {"entity": "task", "id": task_id, "before": task, "after": None}
        for task_id, task in old_tasks.items()
    )
    return delta


def legacy_report(snapshot: Object) -> str:
    checklist = snapshot["checklist"]
    # Indented code blocks keep user text inert in Markdown.
    lines = [
        "# Checklist report",
        "",
        f"Status: {checklist['status']}",
        "",
        "## Goal",
        "",
    ]
    lines.extend(f"    {line}" for line in checklist["goal"].splitlines())
    if checklist["summary"] is not None:
        lines.extend(["", "## Summary", ""])
        lines.extend(f"    {line}" for line in checklist["summary"].splitlines())
    for task in snapshot["tasks"]:
        lines.extend(["", f"## {task['id']} — {task['status']}", ""])
        for key in (
            "title",
            "acceptance_json",
            "method",
            "result",
            "evidence_json",
            "reason",
        ):
            if task[key]:
                lines.append(f"    {key}: {canonical(task[key])}")
    return "\n".join(lines) + "\n"


def report(snapshot: Object, history: list[Object]) -> str:
    checklist, tasks = snapshot["checklist"], snapshot["tasks"]
    if checklist["render_version"] == 1:
        return legacy_report(snapshot)
    completed = sum(task["status"] == "completed" for task in tasks)
    lines = [
        "# Checklist report",
        "",
        f"Status: **{checklist['status']}** · Progress: {completed}/{len(tasks)}",
        f"Checklist: {checklist['id']} · Revision: {checklist['revision']}",
        "",
        "## Goal",
        "",
        *[f"    {line}" for line in checklist["goal"].splitlines()],
        "",
        "## Tasks",
        "",
    ]
    for task in tasks:
        mark = "x" if task["status"] == "completed" else " "
        title = "".join(
            f"\\{char}" if char in r"""\`*_{}[]<>()#+-.!|~&""" else char
            for char in " ".join(task["title"].split())
            if char.isprintable()
        )
        lines.extend(
            [f"- [{mark}] {task['id']} — {title}", f"  - Status: {task['status']}"]
        )
        details = [
            ("description", "Description"),
            ("acceptance_json", "Criteria"),
            ("depends_json", "Dependencies"),
            ("method", "Method"),
            ("result", "Result"),
            ("evidence_json", "Evidence"),
            ("reason", "Reason"),
        ]
        if checklist["render_version"] != 3:
            details = details[1:]
        for key, label in details:
            if task[key]:
                values = task[key] if isinstance(task[key], list) else [task[key]]
                lines.extend(
                    ["", *[f"        {label}: {value!r}" for value in values], ""]
                )
    if checklist["summary"] is not None:
        lines.extend(
            [
                "",
                "## Summary",
                "",
                *[f"    {line}" for line in checklist["summary"].splitlines()],
            ]
        )
    lines.extend(["", "## History", ""])
    lines.extend(
        f"    {event['seq']} {event['kind']} {event['at']}" for event in history
    )
    return "\n".join(lines) + "\n"


def report_history(
    db: sqlite3.Connection, checklist_id: str, limit: int = 20
) -> list[Object]:
    rows = db.execute(
        "SELECT seq,kind,at FROM event WHERE checklist_id=? ORDER BY seq DESC LIMIT ?",
        (checklist_id, limit),
    ).fetchall()
    return [dict(row) for row in reversed(rows)]


class Store:
    def __init__(self, path: Path, project_id: str):
        self.path = path
        self.project_id = project_id
        with self.transaction(write=True, initialize=True) as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                ddl = (
                    files(__package__)
                    .joinpath("schema.sql")
                    .read_text(encoding="utf-8")
                )
                for statement in ddl.split(";"):
                    if statement.strip():
                        db.execute(statement)
                db.execute(
                    "INSERT INTO project_state VALUES(1,?,0,NULL)", (project_id,)
                )
            elif version != 1:
                raise Failure("E_STORAGE", "Unsupported database version")
            project = self.project(db)
            opened = db.execute(
                "SELECT id FROM checklist WHERE status IN ('draft','active')"
            ).fetchall()
            expected = project["open_checklist_id"]
            if project["project_id"] != project_id or [row["id"] for row in opened] != (
                [expected] if expected else []
            ):
                raise Failure(
                    "E_STORAGE", "Database project identity or open pointer mismatch"
                )

    @contextmanager
    def transaction(
        self, *, write: bool, initialize: bool = False
    ) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, isolation_level=None, timeout=5)
        try:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA synchronous=FULL")
            if (
                initialize
                and db.execute("PRAGMA journal_mode=WAL").fetchone()[0] != "wal"
            ):
                raise Failure("E_STORAGE", "Could not enable SQLite WAL")
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    @staticmethod
    def project(db: sqlite3.Connection) -> sqlite3.Row:
        row = db.execute("SELECT * FROM project_state WHERE singleton=1").fetchone()
        if not isinstance(row, sqlite3.Row):
            raise Failure("E_STORAGE", "Project record is missing")
        return row

    @staticmethod
    def snapshot(db: sqlite3.Connection, checklist_id: str) -> Object:
        row = db.execute(
            "SELECT * FROM checklist WHERE id=?", (checklist_id,)
        ).fetchone()
        if row is None:
            raise Failure("E_NOT_FOUND", "Checklist not found")
        tasks = []
        for task_row in db.execute(
            "SELECT * FROM task WHERE checklist_id=? ORDER BY position", (checklist_id,)
        ):
            task = decode(task_row, "checklist_id")
            task["required"] = bool(task["required"])
            tasks.append(task)
        return {"checklist": dict(row), "tasks": tasks}

    def call(self, tool: str, args: Object, *, limit: int = INLINE_LIMIT) -> Object:
        if tool == "checklist_llm" and args.get("action") == "import":
            try:
                size = len(args["payload"].encode())
            except UnicodeError as exc:
                raise Failure("E_INPUT", "Snapshot is not valid UTF-8") from exc
            if size > limit:
                raise Failure(
                    "E_LIMIT",
                    "Snapshot exceeds byte limit; use CLI for large files",
                    limit=limit,
                )
        with self.transaction(write="request_id" in args) as db:
            if "request_id" in args:
                result = self.mutate(db, tool, args)
            elif tool == "checklist_llm":
                return self.resume(db, args)
            else:
                snapshot = self.snapshot(db, args["checklist_id"])
                if tool == "checklist_get":
                    return self.get(db, snapshot, args)
                if tool == "checklist_next":
                    return self.next_tasks(snapshot, args["max_tasks"])
                return self.export(db, snapshot, args["format"], limit)
        if tool == "checklist_finalize":
            from .projection import publish

            try:
                publish(self, args["checklist_id"])
            except (OSError, sqlite3.Error, Failure):
                # The committed receipt is authoritative; CLI can retry publication.
                pass
        return result

    def resume(self, db: sqlite3.Connection, args: Object) -> Object:
        project = self.project(db)
        checklist_id = args.get("checklist_id", project["open_checklist_id"])
        result: Object = {
            "project_id": project["project_id"],
            "project_revision": project["project_revision"],
            "found": checklist_id is not None,
            "items": [],
        }
        if checklist_id is not None:
            result["state"] = state(self.snapshot(db, checklist_id))
        if "checklist_id" not in args:
            rows = db.execute(
                "SELECT id AS checklist_id,status,revision FROM checklist "
                "WHERE id>? ORDER BY id LIMIT 21",
                (args.get("after_id", ""),),
            ).fetchall()
            result["items"] = [dict(row) for row in rows[:20]]
            if len(rows) > 20:
                result["next_after_id"] = rows[19]["checklist_id"]
        return result

    @staticmethod
    def get(db: sqlite3.Connection, snapshot: Object, args: Object) -> Object:
        result: Object = {"state": state(snapshot)}
        tasks = {task["id"]: task for task in snapshot["tasks"]}
        if "task_id" in args:
            return {**result, "task": find_task(tasks, args["task_id"])}
        after = args.get("after", 0)
        if args.get("view", "tasks") == "events":
            key = "seq"
            items = [
                dict(row)
                for row in db.execute(
                    "SELECT seq,kind,at,state_hash FROM event WHERE checklist_id=? AND seq>? "
                    "ORDER BY seq LIMIT 11",
                    (args["checklist_id"], after),
                )
            ]
        else:
            key = "position"
            items = [
                {
                    field: task[field]
                    for field in ("id", "position", "title", "status", "required")
                }
                for task in tasks.values()
                if task[key] > after
            ]
        result["items"] = items[:10]
        if len(items) > 10:
            result["next_after"] = items[9][key]
        return result

    @staticmethod
    def next_tasks(snapshot: Object, maximum: int) -> Object:
        tasks = {task["id"]: task for task in snapshot["tasks"]}
        mode = snapshot["checklist"]["status"]
        candidates: list[Object] = []
        if mode == "active":
            working = [
                task for task in tasks.values() if task["status"] == "in_progress"
            ]
            ready = [
                task
                for task in tasks.values()
                if task["status"] == "pending"
                and not unfinished_dependency(task, tasks)
            ]
            if working:
                mode, candidates = "working", working
            elif ready:
                mode = "ready"
                candidates = sorted(
                    ready, key=lambda task: PRIORITIES.index(task["priority"])
                )
            elif not blocking(snapshot["tasks"]):
                mode = "done"
            else:
                mode = "blocked"
                candidates = [
                    task
                    for task in tasks.values()
                    if task["status"] in {"pending", "blocked", "failed"}
                ]
        hints = {
            "draft": "Activate the checklist.",
            "working": "Complete or block the current task.",
            "ready": "Read the task and record start before doing the work.",
            "done": "Call checklist_finalize.",
            "blocked": "Inspect blockers; reopen when resolved.",
            "completed": "The checklist is finalized.",
            "abandoned": "The checklist is abandoned.",
        }
        result: Object = {
            "state": state(snapshot),
            "mode": mode,
            "tasks": [],
            "done": mode == "done",
            "next_hint": hints[mode],
        }
        for task in candidates[:maximum]:
            item = {key: task[key] for key in ("id", "title", "status", "required")}
            if mode == "blocked":
                dependency = unfinished_dependency(task, tasks)
                if task["status"] == "blocked":
                    item["reason"] = "blocked"
                elif dependency:
                    item.update(reason="dependency", dependency_id=dependency)
                else:
                    item["reason"] = "retry"
            result["tasks"].append(item)
            if len(canonical(result).encode()) > 4096:
                result["tasks"].pop()
                break
        return result

    def mutate(self, db: sqlite3.Connection, tool: str, args: Object) -> Object:
        action = args.get("action")
        creating = tool == "checklist_llm" and action in {"init", "import"}
        request_id = args["request_id"]
        scope = "project" if creating else args["checklist_id"]
        request_hash = digest(
            canonical(
                {key: value for key, value in args.items() if key != "request_id"}
            )
        )
        receipt = db.execute(
            "SELECT request_hash,response_json FROM receipt WHERE scope=? AND tool=? AND request_id=?",
            (scope, tool, request_id),
        ).fetchone()
        if receipt is not None:
            if receipt["request_hash"] != request_hash:
                raise Failure(
                    "E_IDEMPOTENCY", "Request ID already used with different arguments"
                )
            response: Object = json.loads(receipt["response_json"])
            return response
        before = None if creating else self.snapshot(db, scope)
        project = self.project(db)
        revision = (
            project["project_revision"]
            if before is None
            else before["checklist"]["revision"]
        )
        if revision != args["expect_revision"]:
            raise Failure("E_CONFLICT", "Revision mismatch", revision=revision)
        now = (
            datetime.now(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")
        )
        extra: Object = {}
        if action == "import":
            from .snapshot import load_snapshot

            after = load_snapshot(db, args["payload"])
            checklist = after["checklist"]
            if checklist["status"] in OPEN:
                self.set_open(db, checklist["id"])
            else:
                db.execute(
                    "UPDATE project_state SET project_revision=project_revision+1"
                )
            response = {"state": state(after)}
            db.execute(
                "INSERT INTO receipt VALUES (?,?,?,?,?)",
                (scope, tool, request_id, request_hash, canonical(response)),
            )
            return response
        if before is None:
            if project["open_checklist_id"] is not None:
                raise Failure(
                    "E_CONFLICT",
                    "Project already has an open checklist",
                    revision=revision,
                )
            if not any(task["required"] for task in args["plan"]):
                raise Failure("E_INPUT", "Plan must contain at least one required task")
            checklist_id = str(uuid4())
            db.execute(
                "INSERT INTO checklist (id,goal,status,revision,next_task_seq,created_at,"
                "updated_at,activated_at) VALUES (?,?,?,1,1,?,?,?)",
                (
                    checklist_id,
                    args["goal"],
                    "active" if args["start"] else "draft",
                    now,
                    now,
                    now if args["start"] else None,
                ),
            )
            self.insert_tasks(
                db, self.snapshot(db, checklist_id), args["plan"], None, now
            )
            self.set_open(db, checklist_id)
            kind = "init"
        else:
            checklist_id = scope
            if before["checklist"]["status"] not in OPEN:
                raise Failure("E_STATE", "Closed checklist is immutable")
            db.execute(
                "UPDATE checklist SET revision=revision+1,updated_at=? WHERE id=?",
                (now, scope),
            )
            kind, extra = self.apply(db, before, tool, args, now)
        after = self.snapshot(db, checklist_id)
        db.execute(
            "INSERT INTO event VALUES (?,?,?,?,?,?)",
            (
                checklist_id,
                after["checklist"]["revision"],
                kind,
                now,
                canonical(changes(before, after)),
                digest(canonical(after)),
            ),
        )
        response = {"state": state(after), **extra}
        db.execute(
            "INSERT INTO receipt VALUES (?,?,?,?,?)",
            (scope, tool, request_id, request_hash, canonical(response)),
        )
        reserve = int(after["checklist"]["status"] in OPEN)
        if after["checklist"]["revision"] > 10_000 - reserve:
            raise Failure("E_LIMIT", "Portable snapshot event limit exceeded")
        self.export(db, after, "json", FILE_LIMIT - reserve * 64 * 1024)
        return response

    @staticmethod
    def set_open(db: sqlite3.Connection, checklist_id: str | None) -> None:
        db.execute(
            "UPDATE project_state SET open_checklist_id=?,project_revision=project_revision+1",
            (checklist_id,),
        )

    def apply(
        self, db: sqlite3.Connection, before: Object, tool: str, args: Object, now: str
    ) -> tuple[str, Object]:
        checklist = before["checklist"]
        checklist_id = checklist["id"]
        if tool == "checklist_add":
            added = self.insert_tasks(db, before, args["tasks"], args.get("after"), now)
            return "add", {"added": added}
        if tool == "checklist_llm":
            if args["action"] == "replan":
                return "replan", {"added": self.replan(db, before, args, now)}
            if args["action"] == "reset":
                db.execute(
                    "UPDATE checklist SET status='abandoned',closed_at=?,close_reason=? WHERE id=?",
                    (now, args["reason"], checklist_id),
                )
                self.set_open(db, None)
                return "reset", {}
            if checklist["status"] != "draft":
                raise Failure("E_STATE", "Only a draft can be activated")
            db.execute(
                "UPDATE checklist SET status='active',activated_at=? WHERE id=?",
                (now, checklist_id),
            )
            return "activate", {}
        if tool == "checklist_finalize":
            blockers = blocking(before["tasks"])
            if checklist["status"] != "active" or blockers:
                raise Failure(
                    "E_FINALIZE",
                    "Checklist does not satisfy the completion gate",
                    blocking=blockers[:10],
                    total=len(blockers),
                )
            final = self.snapshot(db, checklist_id)
            final["checklist"].update(
                status="completed",
                closed_at=now,
                summary=args.get("summary"),
                render_version=3,
            )
            history = report_history(db, checklist_id, 19)
            history.append(
                {"seq": final["checklist"]["revision"], "kind": "finalize", "at": now}
            )
            report_hash = digest(report(final, history))
            db.execute(
                "UPDATE checklist SET status='completed',closed_at=?,summary=?,render_version=3,"
                "report_hash=? WHERE id=?",
                (now, args.get("summary"), report_hash, checklist_id),
            )
            self.set_open(db, None)
            return "finalize", {"closed_at": now, "report_hash": report_hash}
        if checklist["status"] != "active":
            raise Failure("E_STATE", "Task transitions require an active checklist")
        return transition(db, before, args, now)

    def replan(
        self, db: sqlite3.Connection, before: Object, args: Object, now: str
    ) -> dict[str, str]:
        removed = set(args["remove"])
        if not removed and not args["tasks"]:
            raise Failure("E_INPUT", "Replan must remove or add tasks")
        tasks = {task["id"]: task for task in before["tasks"]}
        if any(task["status"] == "in_progress" for task in tasks.values()):
            raise Failure("E_STATE", "Cannot replan while a task is in progress")
        for task_id in args["remove"]:
            task = find_task(tasks, task_id)
            if task["required"] or task["status"] != "pending":
                raise Failure("E_STATE", "Only optional pending tasks can be removed")
        for task_id, task in tasks.items():
            if task_id not in removed and removed.intersection(task["depends_json"]):
                raise Failure(
                    "E_DEPENDENCY", "A retained task depends on a removed task"
                )
        checklist_id = before["checklist"]["id"]
        db.executemany(
            "DELETE FROM task WHERE checklist_id=? AND id=?",
            ((checklist_id, task_id) for task_id in args["remove"]),
        )
        return self.insert_tasks(
            db, self.snapshot(db, checklist_id), args["tasks"], None, now
        )

    @staticmethod
    def insert_tasks(
        db: sqlite3.Connection,
        snapshot: Object,
        plan: list[Object],
        after: str | None,
        now: str,
    ) -> dict[str, str]:
        checklist = snapshot["checklist"]
        existing = {task["id"]: task for task in snapshot["tasks"]}
        if len(existing) + len(plan) > 200:
            raise Failure("E_LIMIT", "Checklist task limit exceeded")
        sequence = checklist["next_task_seq"]
        added = {
            task["ref"]: f"T-{sequence + index:03d}" for index, task in enumerate(plan)
        }
        if len(added) != len(plan):
            raise Failure("E_INPUT", "Duplicate plan reference")
        graph = {task_id: task["depends_json"] for task_id, task in existing.items()}
        available = existing.keys() | added.keys()
        for spec in plan:
            if any(ref not in available for ref in spec["depends_on"]):
                raise Failure("E_DEPENDENCY", "Unknown dependency")
            dependencies = [added.get(ref, ref) for ref in spec["depends_on"]]
            if len(dependencies) != len(set(dependencies)):
                raise Failure("E_DEPENDENCY", "Duplicate resolved dependency")
            graph[added[spec["ref"]]] = dependencies
        try:
            tuple(TopologicalSorter(graph).static_order())
        except CycleError as exc:
            raise Failure("E_DEPENDENCY", "Dependency cycle") from exc
        position = (
            max((task["position"] for task in existing.values()), default=0)
            if after is None
            else find_task(existing, after)["position"]
        )
        for task in reversed(list(existing.values())):
            if task["position"] > position:
                db.execute(
                    "UPDATE task SET position=? WHERE checklist_id=? AND id=?",
                    (task["position"] + len(plan), checklist["id"], task["id"]),
                )
        for index, spec in enumerate(plan, position + 1):
            task_id = added[spec["ref"]]
            db.execute(
                "INSERT INTO task (checklist_id,id,position,title,description,status,priority,"
                "required,acceptance_json,depends_json,created_at,updated_at) "
                "VALUES (?,?,?,?,?,'pending',?,?,?,?,?,?)",
                (
                    checklist["id"],
                    task_id,
                    index,
                    spec["title"],
                    spec["description"],
                    spec["priority"],
                    spec["required"],
                    canonical(spec["acceptance_criteria"]),
                    canonical(graph[task_id]),
                    now,
                    now,
                ),
            )
        db.execute(
            "UPDATE checklist SET next_task_seq=? WHERE id=?",
            (sequence + len(plan), checklist["id"]),
        )
        return added

    @staticmethod
    def export(
        db: sqlite3.Connection,
        snapshot: Object,
        format_name: str,
        limit: int = INLINE_LIMIT,
    ) -> Object:
        checklist = snapshot["checklist"]
        checklist_id = checklist["id"]
        if format_name == "markdown":
            content = report(snapshot, report_history(db, checklist_id))
        else:
            events = [
                decode(row, "checklist_id")
                for row in db.execute(
                    "SELECT * FROM event WHERE checklist_id=? ORDER BY seq",
                    (checklist_id,),
                )
            ]
            if format_name == "jsonl":
                content = "".join(canonical(event) + "\n" for event in events)
            else:
                receipts = [
                    decode(row, "scope")
                    for row in db.execute(
                        "SELECT * FROM receipt WHERE scope=? ORDER BY tool,request_id",
                        (checklist_id,),
                    )
                ]
                payload = {
                    "schema": "checklist/snapshot/1",
                    **snapshot,
                    "events": events,
                    "receipts": receipts,
                }
                content = canonical({**payload, "checksum": digest(canonical(payload))})
        if len(content.encode()) > limit:
            raise Failure("E_LIMIT", "Export exceeds byte limit", limit=limit)
        return {
            "checklist_id": checklist_id,
            "revision": checklist["revision"],
            "format": format_name,
            "content": content,
            "sha256": digest(content),
        }


def find_task(tasks: dict[str, Object], task_id: str) -> Object:
    if task_id not in tasks:
        raise Failure("E_NOT_FOUND", "Task not found")
    return tasks[task_id]


def unfinished_dependency(task: Object, tasks: dict[str, Object]) -> str | None:
    return next(
        (
            candidate["id"]
            for candidate in tasks.values()
            if candidate["id"] in task["depends_json"]
            and candidate["status"] != "completed"
        ),
        None,
    )


TRANSITIONS = {
    "start": ({"pending"}, "in_progress"),
    "block": ({"pending", "in_progress"}, "blocked"),
    "reopen": ({"blocked", "failed", "completed", "skipped"}, "pending"),
    "completed": ({"in_progress"}, "completed"),
    "failed": ({"in_progress"}, "failed"),
    "skipped": ({"pending", "blocked", "in_progress"}, "skipped"),
}


def transition(
    db: sqlite3.Connection, snapshot: Object, args: Object, now: str
) -> tuple[str, Object]:
    tasks = {task["id"]: task for task in snapshot["tasks"]}
    task = find_task(tasks, args["task_id"])
    action = args.get("action") or args["outcome"]
    allowed, status = TRANSITIONS[action]
    if task["status"] not in allowed or (action == "skipped" and task["required"]):
        raise Failure("E_STATE", "Task transition is not permitted")
    if action in {"start", "completed", "failed"} and unfinished_dependency(
        task, tasks
    ):
        raise Failure("E_DEPENDENCY", "Task has unfinished dependencies")
    if action == "start" and any(
        item["status"] == "in_progress" for item in tasks.values()
    ):
        raise Failure("E_STATE", "Another task is already in progress")
    if action in {"completed", "failed"} and not task["method"]:
        raise Failure("E_EVIDENCE", "Current attempt has no recorded method")
    if action == "reopen":
        descendants = {task["id"]}
        frontier = [task["id"]]
        while frontier:
            parent = frontier.pop()
            for candidate in tasks.values():
                if (
                    parent not in candidate["depends_json"]
                    or candidate["id"] in descendants
                ):
                    continue
                if candidate["status"] in {"in_progress", "completed", "failed"}:
                    raise Failure(
                        "E_DEPENDENCY",
                        "A dependent task has already started or finished",
                    )
                descendants.add(candidate["id"])
                frontier.append(candidate["id"])
    method = args.get("method", task["method"])
    started = now if action == "start" else task["started_at"]
    if action == "reopen":
        method = started = None
    finished = now if status in TERMINAL or (action == "block" and started) else None
    db.execute(
        "UPDATE task SET status=?,method=?,result=?,evidence_json=?,reason=?,updated_at=?,"
        "started_at=?,finished_at=? WHERE checklist_id=? AND id=?",
        (
            status,
            method,
            args.get("result"),
            canonical(args.get("evidence", [])),
            args.get("reason"),
            now,
            started,
            finished,
            snapshot["checklist"]["id"],
            task["id"],
        ),
    )
    return action, {"task_id": task["id"], "task_status": status}
