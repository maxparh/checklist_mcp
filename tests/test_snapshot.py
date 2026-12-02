import json
import sqlite3
import subprocess
import sys
from uuid import uuid4

import pytest

from checklist_llm_mcp.core import (
    FILE_LIMIT,
    INLINE_LIMIT,
    Failure,
    Store,
    canonical,
    digest,
)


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


def test_snapshot_round_trip_after_reopen(tmp_path):
    project = str(uuid4())
    source = Store(tmp_path / "source.db", project)
    destination = Store(tmp_path / "destination.db", project)
    target, _, _ = workflow(source, 2)
    reopened = source.call(
        "checklist_update",
        {
            **target,
            "task_id": "T-001",
            "action": "reopen",
            "reason": "Recheck the fixture",
            "request_id": str(uuid4()),
            "expect_revision": 3,
        },
    )
    export = {**target, "format": "json"}
    snapshot = source.call("checklist_export", export)
    imported = destination.call(
        "checklist_llm",
        {
            "action": "import",
            "payload": snapshot["content"],
            "request_id": str(uuid4()),
            "expect_revision": 0,
        },
    )
    assert imported["state"] == reopened["state"]
    assert destination.call("checklist_export", export) == snapshot


def test_large_cli_round_trip(tmp_path):
    project = str(uuid4())
    source, destination = tmp_path / "source", tmp_path / "destination"

    def cli(root, *args, check=True):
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
            check=check,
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
    contents = snapshot.read_bytes()
    existing = cli(source, *export, snapshot, check=False)
    assert existing.returncode == 2 and "E_STORAGE" in existing.stderr
    assert snapshot.read_bytes() == contents
    unavailable = cli(source, *export, snapshot / "child.json", check=False)
    assert unavailable.returncode == 2 and "E_STORAGE" in unavailable.stderr
    wrong_project = cli(destination, *export, copy, check=False)
    assert wrong_project.returncode == 2 and "E_NOT_FOUND" in wrong_project.stderr
    assert not copy.exists()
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


@pytest.mark.parametrize(
    ("limit", "reserve", "closed"),
    [(INLINE_LIMIT, 0, False), (FILE_LIMIT, 64 * 1024, False), (FILE_LIMIT, 0, True)],
    ids=["inline-open", "file-open", "file-closed"],
)
@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_snapshot_byte_boundary(tmp_path, limit, reserve, closed, offset):
    project = str(uuid4())
    source = Store(tmp_path / "source.db", project)
    target, _, _ = workflow(source, 2)
    if closed:
        source.call(
            "checklist_llm",
            {
                **target,
                "action": "reset",
                "reason": "Close boundary fixture",
                "request_id": str(uuid4()),
                "expect_revision": 3,
            },
        )
    payload = source.call(
        "checklist_export", {**target, "format": "json"}, limit=limit
    )["content"]
    assert len(payload.encode("utf-8")) > len(payload)
    payload += " " * (limit - reserve + offset - len(payload.encode("utf-8")))
    destination = Store(tmp_path / "destination.db", project)
    args = {
        "action": "import",
        "payload": payload,
        "request_id": str(uuid4()),
        "expect_revision": 0,
    }
    if offset > 0:
        with pytest.raises(Failure, match="byte limit"):
            destination.call("checklist_llm", args, limit=limit)
        with destination.transaction(write=False) as db:
            for table in ("checklist", "task", "event", "receipt"):
                assert db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 0
    else:
        restored = destination.call("checklist_llm", args, limit=limit)
        assert restored["state"]["checklist_id"] == target["checklist_id"]


@pytest.mark.parametrize("revision", ["-1", str(2**63)])
def test_cli_import_rejects_out_of_range_revision_quickly(tmp_path, revision):
    root = tmp_path / "data"
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "checklist_llm_mcp",
            "--data-dir",
            str(root),
            "--project-id",
            str(uuid4()),
            "import",
            "--input",
            "unused.json",
            "--request-id",
            str(uuid4()),
            "--expect-revision",
            revision,
        ],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert result.returncode == 2
    assert "revision must be between" in result.stderr
    assert not root.exists()


def test_long_history_pagination_and_restore(tmp_path, monkeypatch):
    project = str(uuid4())
    source = Store(tmp_path / "source.db", project)
    state = source.call(
        "checklist_llm",
        {
            "action": "init",
            "goal": "H",
            "start": True,
            "request_id": str(uuid4()),
            "expect_revision": 0,
            "plan": [
                {
                    "ref": "sample",
                    "title": "Sample",
                    "description": "",
                    "priority": "medium",
                    "required": True,
                    "acceptance_criteria": ["OK"],
                    "depends_on": [],
                }
            ],
        },
    )["state"]
    target = {"checklist_id": state["checklist_id"]}

    def update(revision):
        insert = revision % 2
        return target | {
            "action": "replan",
            "remove": [] if insert else [f"T-{revision // 2 + 1:03d}"],
            "tasks": [
                {
                    "ref": "x",
                    "title": "X",
                    "description": "",
                    "priority": "low",
                    "required": False,
                    "acceptance_criteria": ["X"],
                    "depends_on": [],
                }
            ]
            if insert
            else [],
            "reason": "H",
            "request_id": str(uuid4()),
            "expect_revision": revision,
        }

    # Build via normal mutations, skipping only the repeated full-file scan.
    # The boundary operations and import below use the original implementation.
    with monkeypatch.context() as patch:
        patch.setattr(Store, "export", staticmethod(lambda *args: None))
        with source.transaction(write=True) as db:
            for revision in range(1, 5998):
                source.mutate(db, "checklist_llm", update(revision))

    assert source.call("checklist_llm", update(5998))["state"]["revision"] == 5999

    page = source.call("checklist_get", target | {"view": "events", "after": 5988})
    assert [event["seq"] for event in page["items"]] == list(range(5989, 5999))
    tail = source.call(
        "checklist_get", target | {"view": "events", "after": page["next_after"]}
    )
    assert [event["seq"] for event in tail["items"]] == [5999]
    assert "next_after" not in tail

    export = target | {"format": "json"}
    snapshot = source.call("checklist_export", export, limit=FILE_LIMIT)["content"]
    destination = Store(tmp_path / "destination.db", project)
    restore = {
        "action": "import",
        "expect_revision": 0,
        "request_id": str(uuid4()),
    }
    restored = destination.call(
        "checklist_llm", restore | {"payload": snapshot}, limit=FILE_LIMIT
    )
    assert restored["state"]["revision"] == 5999
    assert (
        destination.call("checklist_export", export, limit=FILE_LIMIT)["content"]
        == snapshot
    )
    closed = destination.call(
        "checklist_llm",
        target
        | {
            "action": "reset",
            "reason": "Close restored workflow",
            "request_id": str(uuid4()),
            "expect_revision": 5999,
        },
    )
    assert closed["state"]["revision"] == 6000
    assert closed["state"]["status"] == "abandoned"
    closed_payload = destination.call("checklist_export", export, limit=FILE_LIMIT)[
        "content"
    ]
    overflow = json.loads(closed_payload)
    overflow["events"].extend([{}] * 4001)
    del overflow["checksum"]
    overflow["checksum"] = digest(canonical(overflow))
    third = Store(tmp_path / "third.db", project)
    with pytest.raises(Failure, match="event or receipt limit"):
        third.call(
            "checklist_llm",
            restore | {"payload": canonical(overflow)},
            limit=FILE_LIMIT,
        )
    assert not third.call("checklist_llm", {"action": "resume"})["found"]
