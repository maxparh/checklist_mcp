import sqlite3
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

from checklist_llm_mcp.core import Failure, Store


def task(ref):
    return {
        "ref": ref,
        "title": ref,
        "description": "",
        "priority": "medium",
        "required": True,
        "acceptance_criteria": ["OK"],
        "depends_on": [],
    }


def test_batch_rollback_replay_and_concurrent_start(tmp_path):
    store = Store(tmp_path / "checklist.sqlite3", str(uuid4()))
    initial = store.call(
        "checklist_llm",
        {
            "action": "init",
            "request_id": str(uuid4()),
            "expect_revision": 0,
            "goal": "Check transactions",
            "start": True,
            "plan": [task("first"), task("last")],
        },
    )["state"]
    target = {"checklist_id": initial["checklist_id"]}
    batch = {
        **target,
        "expect_revision": 1,
        "request_id": str(uuid4()),
        "tasks": [task("insert_a"), task("insert_b")],
        "after": "T-001",
    }
    with store.transaction(write=True) as db:
        db.execute(
            "CREATE TRIGGER reject_second BEFORE INSERT ON task WHEN NEW.id='T-004' "
            "BEGIN SELECT RAISE(ABORT, 'fixture failure'); END"
        )
    with pytest.raises(sqlite3.IntegrityError, match="fixture failure"):
        store.call("checklist_add", batch)
    with store.transaction(write=True) as db:
        assert [
            tuple(row)
            for row in db.execute("SELECT id,position FROM task ORDER BY position")
        ] == [
            ("T-001", 1),
            ("T-002", 2),
        ]
        assert db.execute("SELECT revision,next_task_seq FROM checklist").fetchone()[
            :
        ] == (1, 3)
        assert db.execute("SELECT COUNT(*) FROM event").fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM receipt").fetchone()[0] == 1
        db.execute("DROP TRIGGER reject_second")
    added = store.call("checklist_add", batch)
    assert added["added"] == {"insert_a": "T-003", "insert_b": "T-004"}
    assert store.call("checklist_add", batch) == added
    assert [row["id"] for row in store.call("checklist_get", target)["items"]] == [
        "T-001",
        "T-003",
        "T-004",
        "T-002",
    ]

    def start(task_id):
        try:
            response = store.call(
                "checklist_update",
                {
                    **target,
                    "expect_revision": 2,
                    "request_id": str(uuid4()),
                    "task_id": task_id,
                    "action": "start",
                    "method": "Read notes",
                },
            )
        except Failure as exc:
            return exc.payload["code"]
        return response["task_status"]

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(start, ("T-001", "T-002"))) == [
            "E_CONFLICT",
            "in_progress",
        ]
    snapshot = store.call("checklist_get", target)["state"]
    assert snapshot["counts"]["in_progress"] == 1
    assert snapshot["revision"] == 3
