import json
import re
import sqlite3
from datetime import datetime
from graphlib import TopologicalSorter
from typing import Any
from uuid import UUID

from .core import (
    FILE_LIMIT,
    OPEN,
    PRIORITIES,
    STATUSES,
    TRANSITIONS,
    Failure,
    Object,
    blocking,
    canonical,
    changes,
    digest,
    report,
    state,
    unfinished_dependency,
)

CHECKLIST = [
    "id",
    "goal",
    "status",
    "revision",
    "next_task_seq",
    "created_at",
    "updated_at",
    "activated_at",
    "closed_at",
    "close_reason",
    "summary",
    "render_version",
    "report_hash",
]
TASK = [
    "id",
    "position",
    "title",
    "description",
    "status",
    "priority",
    "required",
    "acceptance_json",
    "depends_json",
    "method",
    "result",
    "evidence_json",
    "reason",
    "created_at",
    "updated_at",
    "started_at",
    "finished_at",
]
EVENT = ["seq", "kind", "at", "delta_json", "state_hash"]
RECEIPT = ["tool", "request_id", "request_hash", "response_json"]
TOOLS = {
    "activate": "checklist_llm",
    "reset": "checklist_llm",
    "replan": "checklist_llm",
    "add": "checklist_add",
    "finalize": "checklist_finalize",
    **{
        action: "checklist_update"
        if action in {"start", "block", "reopen"}
        else "checklist_complete"
        for action in TRANSITIONS
    },
}


def require(condition: Any) -> None:
    if not condition:
        raise ValueError("Invalid snapshot")


def fields(value: Any, keys: list[str]) -> None:
    require(isinstance(value, dict) and value.keys() == set(keys))


def integer(value: str) -> int:
    number = int(value)
    require(-(2**63) <= number < 2**63)
    return number


def pairs(items: list[tuple[str, Any]]) -> Object:
    value = dict(items)
    require(len(value) == len(items))
    return value


def reject_number(value: str) -> Any:
    raise ValueError("Snapshot requires integer numbers")


def text(value: Any, maximum: int, *, blank: bool = False) -> None:
    require(
        isinstance(value, str) and len(value) <= maximum and (blank or value.strip())
    )


def timestamp(value: str) -> datetime:
    require(isinstance(value, str) and value.endswith("Z"))
    return datetime.fromisoformat(value)


def task_number(value: str) -> int:
    require(isinstance(value, str) and re.fullmatch(r"T-[0-9]{3,19}", value))
    number = int(value[2:])
    require(number > 0 and value == f"T-{number:03}")
    return number


def validate_state(snapshot: Object, checklist_id: str, revision: int) -> None:
    fields(snapshot, ["checklist", "tasks"])
    checklist, tasks = snapshot["checklist"], snapshot["tasks"]
    fields(checklist, CHECKLIST)
    require(checklist["id"] == checklist_id)
    require(type(checklist["revision"]) is int and checklist["revision"] == revision)
    text(checklist["goal"], 1000)
    status = checklist["status"]
    require(status in OPEN | {"completed", "abandoned"})
    created = timestamp(checklist["created_at"])
    updated = timestamp(checklist["updated_at"])
    require(created <= updated)
    activated, closed = checklist["activated_at"], checklist["closed_at"]
    require((closed is None) == (status in OPEN))
    require(status != "draft" or activated is None)
    require(status not in {"active", "completed"} or activated is not None)
    for value in (activated, closed):
        if value is not None:
            require(created <= timestamp(value) <= updated)
    if status == "abandoned":
        text(checklist["close_reason"], 1000)
    else:
        require(checklist["close_reason"] is None)
    require(isinstance(tasks, list) and 1 <= len(tasks) <= 200)
    graph: dict[str, list[str]] = {}
    previous_position = 0
    next_seq = checklist["next_task_seq"]
    require(type(next_seq) is int and next_seq >= 1)
    for task in tasks:
        fields(task, TASK)
        task_id = task["id"]
        require(task_number(task_id) < next_seq and task_id not in graph)
        position = task["position"]
        require(type(position) is int and position > previous_position)
        previous_position = position
        text(task["title"], 120)
        text(task["description"], 1000, blank=True)
        task_status = task["status"]
        require(task_status in STATUSES and task["priority"] in PRIORITIES)
        require(type(task["required"]) is bool)
        require(task_status != "skipped" or not task["required"])
        require(status != "draft" or task_status == "pending")
        for key, minimum, maximum, size in (
            ("acceptance_json", 1, 5, 240),
            ("evidence_json", 0, 10, 400),
        ):
            items = task[key]
            require(isinstance(items, list) and minimum <= len(items) <= maximum)
            for item in items:
                text(item, size)
        dependencies = task["depends_json"]
        require(isinstance(dependencies, list) and len(dependencies) <= 20)
        require(len(set(dependencies)) == len(dependencies))
        graph[task_id] = dependencies
        for key, size in (("method", 1000), ("result", 2000), ("reason", 1000)):
            if task[key] is not None:
                text(task[key], size)
        task_created = timestamp(task["created_at"])
        task_updated = timestamp(task["updated_at"])
        require(created <= task_created <= task_updated <= updated)
        started, finished = task["started_at"], task["finished_at"]
        require((started is None) == (task["method"] is None))
        require(task_status not in {"in_progress", "completed", "failed"} or started)
        require(task_status != "pending" or started is None)
        require(
            (finished is not None)
            == (
                task_status in {"completed", "failed", "skipped"}
                or (task_status == "blocked" and started is not None)
            )
        )
        if started is not None:
            require(task_created <= timestamp(started) <= task_updated)
        if finished is not None:
            require(
                timestamp(started or task["created_at"])
                <= timestamp(finished)
                <= task_updated
            )
        require(
            (task["result"] is not None) == (task_status in {"completed", "failed"})
        )
        require(bool(task["evidence_json"]) == (task_status == "completed"))
        if task_status != "pending":
            require(
                (task["reason"] is not None) == (task_status in {"blocked", "skipped"})
            )
    require(any(task["required"] for task in tasks))
    require(sum(task["status"] == "in_progress" for task in tasks) <= 1)
    require(all(dep in graph for deps in graph.values() for dep in deps))
    list(TopologicalSorter(graph).static_order())
    if status == "completed":
        require(
            not blocking(tasks)
            and type(checklist["render_version"]) is int
            and checklist["render_version"] in {1, 2, 3}
        )
        if checklist["summary"] is not None:
            text(checklist["summary"], 2000)
    else:
        require(
            all(
                checklist[key] is None
                for key in ("summary", "render_version", "report_hash")
            )
        )


def replay(payload: Object) -> dict[int, Object]:
    checklist_id = payload["checklist"]["id"]
    require(str(UUID(checklist_id)) == checklist_id)
    current: Object = {}
    responses: dict[int, Object] = {}
    for seq, event in enumerate(payload["events"], 1):
        fields(event, EVENT)
        require(type(event["seq"]) is int and event["seq"] == seq)
        kind = event["kind"]
        delta = event["delta_json"]
        previous = current
        if seq == 1:
            require(kind == "init")
            current = delta
        else:
            require(kind in TOOLS and previous["checklist"]["status"] in OPEN)
            require(isinstance(delta, list) and delta)
            checklist = previous["checklist"]
            tasks = {task["id"]: task for task in previous["tasks"]}
            for change in delta:
                fields(change, ["entity", "id", "before", "after"])
                entity, key, before, after = (
                    change["entity"],
                    change["id"],
                    change["before"],
                    change["after"],
                )
                if entity == "checklist":
                    require(key == checklist_id and checklist == before)
                    checklist = after
                else:
                    require(entity == "task" and tasks.get(key) == before)
                    if after is None:
                        require(kind == "replan" and before["status"] == "pending")
                        del tasks[key]
                    else:
                        require(after["id"] == key)
                        tasks[key] = after
            current = {
                "checklist": checklist,
                "tasks": sorted(tasks.values(), key=lambda row: row["position"]),
            }
            require(canonical(delta) == canonical(changes(previous, current)))
        validate_state(current, checklist_id, seq)
        checklist = current["checklist"]
        require(event["at"] == checklist["updated_at"])
        require(event["state_hash"] == digest(canonical(current)))
        if checklist["status"] == "completed":
            require(
                checklist["report_hash"]
                == digest(report(current, payload["events"][max(0, seq - 20) : seq]))
            )
        if seq == 1:
            require(
                checklist["status"] in OPEN
                and all(
                    task["status"] == "pending" and task["reason"] is None
                    for task in current["tasks"]
                )
            )
            require(checklist["created_at"] == event["at"])
            require(
                checklist["activated_at"]
                == (event["at"] if checklist["status"] == "active" else None)
            )
            require(checklist["next_task_seq"] == len(current["tasks"]) + 1)
            require(
                all(
                    task_number(task["id"]) == position == task["position"]
                    and task["created_at"] == task["updated_at"] == event["at"]
                    for position, task in enumerate(current["tasks"], 1)
                )
            )
            continue
        old = previous["checklist"]
        require(all(checklist[key] == old[key] for key in ("created_at", "goal")))
        require(timestamp(event["at"]) >= timestamp(old["updated_at"]))
        expected_status = {
            "activate": "active",
            "reset": "abandoned",
            "finalize": "completed",
        }.get(kind, old["status"])
        require(checklist["status"] == expected_status)
        require(kind != "activate" or old["status"] == "draft")
        require(kind != "finalize" or old["status"] == "active")
        require(
            checklist["activated_at"]
            == (event["at"] if kind == "activate" else old["activated_at"])
        )
        require(
            checklist["closed_at"]
            == (event["at"] if kind in {"finalize", "reset"} else None)
        )
        response: Object = {"state": state(current)}
        if kind in TRANSITIONS:
            require(old["status"] == "active" and len(delta) == 2)
            task_change = delta[1]
            allowed, status = TRANSITIONS[kind]
            require(
                task_change["before"]["status"] in allowed
                and task_change["after"]["status"] == status
            )
            require(
                all(
                    task_change["before"][key] == task_change["after"][key]
                    for key in (
                        "position",
                        "title",
                        "description",
                        "priority",
                        "required",
                        "acceptance_json",
                        "depends_json",
                        "created_at",
                    )
                )
            )
            require(task_change["after"]["updated_at"] == event["at"])
            if kind == "reopen":
                require(task_change["after"]["reason"] is not None)
            if kind in {"start", "completed", "failed"}:
                require(
                    unfinished_dependency(
                        task_change["before"],
                        {row["id"]: row for row in previous["tasks"]},
                    )
                    is None
                )
            response.update(task_id=task_change["id"], task_status=status)
        elif kind == "finalize":
            response.update(
                closed_at=checklist["closed_at"], report_hash=checklist["report_hash"]
            )
        added = {
            entry["id"]
            for entry in delta[1:]
            if entry["before"] is None and entry["after"] is not None
        }
        require(checklist["next_task_seq"] == old["next_task_seq"] + len(added))
        require(
            all(
                number == old["next_task_seq"] + offset
                for offset, number in enumerate(sorted(map(task_number, added)))
            )
        )
        require(kind in {"add", "replan"} or not added)
        if kind in {"add", "replan"}:
            require(len(added) <= 25)
            require(
                kind != "replan"
                or not any(
                    task["status"] == "in_progress" for task in previous["tasks"]
                )
            )
            for entry in delta[1:]:
                before, after = entry["before"], entry["after"]
                if before is None:
                    require(
                        after["status"] == "pending"
                        and after["reason"] is None
                        and after["created_at"] == after["updated_at"] == event["at"]
                    )
                elif after is None:
                    require(not before["required"])
                else:
                    require(after == {**before, "position": after["position"]})
        elif kind not in TRANSITIONS:
            require(len(delta) == 1)
        responses[seq] = {
            "tool": TOOLS[kind],
            "response": response,
            "added": added if kind in {"add", "replan"} else None,
        }
    require(
        canonical(current)
        == canonical({key: payload[key] for key in ("checklist", "tasks")})
    )
    return responses


def validate(payload: str) -> Object:
    try:
        document: Object = json.loads(
            payload,
            object_pairs_hook=pairs,
            parse_int=integer,
            parse_float=reject_number,
            parse_constant=reject_number,
        )
        fields(
            document, ["schema", "checklist", "tasks", "events", "receipts", "checksum"]
        )
        require(document["schema"] == "checklist/snapshot/1")
        checksum = document.pop("checksum")
        require(checksum == digest(canonical(document)))
        events, receipts = document["events"], document["receipts"]
        require(isinstance(events, list) and isinstance(receipts, list) and events)
        reserve = int(document["checklist"]["status"] in OPEN)
        if len(events) > 10_000 - reserve or len(receipts) > 10_000 - reserve:
            raise Failure("E_LIMIT", "Snapshot exceeds event or receipt limit")
        if len(payload.encode()) > FILE_LIMIT - reserve * 64 * 1024:
            raise Failure("E_LIMIT", "Snapshot exceeds portable byte limit")
        responses = replay(document)
        previous_key = ("", "")
        for receipt in receipts:
            fields(receipt, RECEIPT)
            tool, request_id = receipt["tool"], receipt["request_id"]
            key = (tool, request_id)
            require(key > previous_key and str(UUID(request_id)) == request_id)
            previous_key = key
            require(re.fullmatch(r"[a-f0-9]{64}", receipt["request_hash"]))
            actual = dict(receipt["response_json"])
            revision = actual["state"]["revision"]
            require(type(revision) is int)
            expected = responses.pop(revision)
            require(tool == expected["tool"])
            if expected["added"] is not None:
                added = actual.pop("added")
                require(
                    isinstance(added, dict) and len(added) == len(expected["added"])
                )
                require(
                    all(re.fullmatch(r"[a-z][a-z0-9_-]{0,39}", ref) for ref in added)
                )
                require(set(added.values()) == expected["added"])
            require(canonical(actual) == canonical(expected["response"]))
        require(not responses)
        return document
    except (
        ValueError,
        LookupError,
        TypeError,
        AttributeError,
        RecursionError,
        OverflowError,
    ) as exc:
        raise Failure("E_INPUT", "Invalid checklist snapshot") from exc


def load_snapshot(db: sqlite3.Connection, payload: str) -> Object:
    document = validate(payload)
    checklist = document["checklist"]
    checklist_id = checklist["id"]
    if db.execute("SELECT 1 FROM checklist WHERE id=?", (checklist_id,)).fetchone():
        raise Failure("E_CONFLICT", "Checklist ID already exists")
    if (
        checklist["status"] in OPEN
        and db.execute("SELECT open_checklist_id FROM project_state").fetchone()[0]
        is not None
    ):
        raise Failure("E_CONFLICT", "Project already has an open checklist")
    for table, columns, rows, scope in (
        ("checklist", CHECKLIST, [checklist], {}),
        ("task", TASK, document["tasks"], {"checklist_id": checklist_id}),
        ("event", EVENT, document["events"], {"checklist_id": checklist_id}),
        ("receipt", RECEIPT, document["receipts"], {"scope": checklist_id}),
    ):
        names = [*scope, *columns]
        placeholders = ",".join("?" for _ in names)
        db.executemany(
            f"INSERT INTO {table} ({','.join(names)}) VALUES ({placeholders})",
            (
                [
                    *scope.values(),
                    *(
                        canonical(row[key]) if key.endswith("_json") else row[key]
                        for key in columns
                    ),
                ]
                for row in rows
            ),
        )
    return document
