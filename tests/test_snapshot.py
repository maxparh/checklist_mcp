import json
import sqlite3
import subprocess
import sys
from uuid import uuid4

import pytest

from checklist_llm_mcp.core import INLINE_LIMIT, Failure, Store, canonical, digest


def workflow(store, count):
    plan = [
        {
            "ref": f"task{i}",
            "title": f"Task {i}",
            "description": "д" * 1000,
            "priority": "medium",
            "required": i < 2,
            "acceptance_criteria": ["Verified"],
            "depends_on": ["task0"] if i == 1 else [],
        }
        for i in range(count)
    ]
    initial = store.call(
        "checklist_llm",
        {
            "action": "init",
            "request_id": str(uuid4()),
            "expect_revision": 0,
            "goal": "Portable workflow",
            "plan": plan,
            "start": True,
        },
    )["state"]
    target = {"checklist_id": initial["checklist_id"]}
    start = {
        **target,
        "task_id": "T-001",
        "action": "start",
        "method": "Inspect",
        "request_id": str(uuid4()),
        "expect_revision": 1,
    }
    started = store.call("checklist_update", start)
    store.call(
        "checklist_complete",
        {
            **target,
            "task_id": "T-001",
            "outcome": "completed",
            "result": "Verified",
            "evidence": ["artifact.txt"],
            "request_id": str(uuid4()),
            "expect_revision": 2,
        },
    )
    return target, start, started


def test_large_cli_round_trip(tmp_path):
    project = str(uuid4())
    source, destination = tmp_path / "source", tmp_path / "destination"

    def cli(root, *args):
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "checklist_llm_mcp",
                "--data-dir",
                str(root),
                "--project-id",
                project,
                *map(str, args),
            ],
            capture_output=True,
            check=True,
            text=True,
        )

    def path(root):
        return root / "projects" / project / "checklist.sqlite3"

    path(source).parent.mkdir(parents=True, mode=0o700)
    for directory in (source, source / "projects"):
        directory.chmod(0o700)
    store = Store(path(source), project)
    path(source).chmod(0o600)
    target, start, started = workflow(store, 80)
    snapshot = tmp_path / "snapshot.json"
    copy = tmp_path / "copy.json"
    export = (
        "export",
        "--checklist-id",
        target["checklist_id"],
        "--format",
        "json",
        "--output",
    )
    cli(source, *export, snapshot)
    assert snapshot.stat().st_size > INLINE_LIMIT
    with pytest.raises(Failure, match="byte limit"):
        store.call("checklist_export", {**target, "format": "json"})
    load = (
        "import",
        "--input",
        snapshot,
        "--request-id",
        str(uuid4()),
        "--expect-revision",
        0,
    )
    assert cli(destination, *load).stdout == cli(destination, *load).stdout
    cli(destination, *export, copy)
    assert snapshot.read_bytes() == copy.read_bytes()
    restored = Store(path(destination), project)
    assert restored.call("checklist_llm", {"action": "resume"})["project_id"] == project
    assert restored.call("checklist_update", start) == started
    args = {
        **target,
        "task_id": "T-002",
        "action": "start",
        "method": "Inspect",
        "request_id": str(uuid4()),
        "expect_revision": 3,
    }
    restored.call("checklist_update", args)
    restored.call(
        "checklist_complete",
        {
            **target,
            "task_id": "T-002",
            "outcome": "completed",
            "result": "Verified",
            "evidence": ["artifact.txt"],
            "request_id": str(uuid4()),
            "expect_revision": 4,
        },
    )
    for i in range(3, 81):
        restored.call(
            "checklist_complete",
            {
                **target,
                "task_id": f"T-{i:03}",
                "outcome": "skipped",
                "reason": "Optional",
                "request_id": str(uuid4()),
                "expect_revision": i + 2,
            },
        )
    final = restored.call(
        "checklist_finalize",
        {
            **target,
            "request_id": str(uuid4()),
            "expect_revision": 83,
        },
    )
    assert final["state"]["status"] == "completed"


def test_import_validation_and_transaction(tmp_path):
    project = str(uuid4())
    source = Store(tmp_path / "source.db", project)
    destination = Store(tmp_path / "destination.db", project)
    target, _, _ = workflow(source, 2)
    payload = source.call("checklist_export", {**target, "format": "json"})["content"]
    args = {
        "action": "import",
        "payload": payload,
        "request_id": str(uuid4()),
        "expect_revision": 0,
    }
    for key, value in (
        ("schema", "checklist/snapshot/2"),
        ("events", []),
        ("receipts", []),
    ):
        invalid = json.loads(payload)
        invalid[key] = value
        del invalid["checksum"]
        invalid["checksum"] = digest(canonical(invalid))
        with pytest.raises(Failure, match="Invalid checklist snapshot"):
            destination.call("checklist_llm", {**args, "payload": canonical(invalid)})
    with pytest.raises(Failure, match="byte limit"):
        destination.call("checklist_llm", {**args, "payload": " " * (INLINE_LIMIT + 1)})
    with destination.transaction(write=True) as db:
        db.execute(
            "CREATE TRIGGER reject_receipt BEFORE INSERT ON receipt "
            "BEGIN SELECT RAISE(ABORT, 'fixture failure'); END"
        )
    with pytest.raises(sqlite3.IntegrityError, match="fixture failure"):
        destination.call("checklist_llm", args)
    with destination.transaction(write=True) as db:
        for table in ("checklist", "task", "event", "receipt"):
            assert db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 0
        db.execute("DROP TRIGGER reject_receipt")
    assert destination.call("checklist_llm", args) == destination.call(
        "checklist_llm", args
    )
    with pytest.raises(Failure, match="Checklist ID already exists"):
        destination.call(
            "checklist_llm", {**args, "request_id": str(uuid4()), "expect_revision": 1}
        )
