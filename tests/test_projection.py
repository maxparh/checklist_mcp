import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
from uuid import uuid4

import pytest

from checklist_llm_mcp.core import Store, digest
from checklist_llm_mcp.doctor import diagnose
from checklist_llm_mcp.projection import publish


def test_report_and_projection_retry(tmp_path):
    store = Store(tmp_path / "store.db", str(uuid4()))
    initial = store.call(
        "checklist_llm",
        {
            "action": "init",
            "request_id": str(uuid4()),
            "expect_revision": 0,
            "goal": "Check\n<script>alert(1)</script>",
            "start": True,
            "plan": [
                {
                    "ref": "task",
                    "title": "[link](https://example.org)",
                    "description": "",
                    "priority": "medium",
                    "required": True,
                    "acceptance_criteria": ["OK"],
                    "depends_on": [],
                }
            ],
        },
    )["state"]
    target = {"checklist_id": initial["checklist_id"]}
    checklist_id = target["checklist_id"]
    first = publish(store, checklist_id)
    assert "Progress: 0/1" in (first / "report.md").read_text(encoding="utf-8")
    store.call(
        "checklist_update",
        {
            **target,
            "task_id": "T-001",
            "action": "start",
            "method": "Inspect",
            "request_id": str(uuid4()),
            "expect_revision": 1,
        },
    )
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
    project_dir = first.parent.parent
    preserved = tmp_path / "preserved"
    project_dir.rename(preserved)
    project_dir.write_text("simulated failure", encoding="utf-8")
    args = {**target, "request_id": str(uuid4()), "expect_revision": 3}
    final = store.call("checklist_finalize", args)
    assert final["state"]["status"] == "completed"
    assert diagnose(store.path, store.project_id)["projection_stale"] == [
        {"checklist_id": checklist_id, "revision": 4}
    ]
    assert (preserved / checklist_id / "1" / "report.md").is_file()
    project_dir.unlink()
    preserved.rename(project_dir)
    with ThreadPoolExecutor(max_workers=2) as pool:
        paths = list(pool.map(lambda _: publish(store, checklist_id), range(2)))
    assert paths[0] == paths[1]
    markdown = (paths[0] / "report.md").read_bytes().decode("utf-8")
    assert final["report_hash"] == digest(markdown)
    assert "- [x] T-001" in markdown and "Progress: 1/1" in markdown
    assert r"\[link\]\(" in markdown
    assert "    <script>" in markdown
    assert "Method: 'Inspect'" in markdown and "Evidence: 'artifact.txt'" in markdown
    assert (
        json.loads((paths[0] / "state.json").read_bytes())["checklist"]["revision"] == 4
    )
    assert store.call("checklist_finalize", args) == final
    assert diagnose(store.path, store.project_id)["projection_stale"] == []


@pytest.fixture
def ready_to_finalize(tmp_path):
    store = Store(tmp_path / "store.db", str(uuid4()))
    state = store.call(
        "checklist_llm",
        {
            "action": "init",
            "request_id": str(uuid4()),
            "expect_revision": 0,
            "goal": "Review projections",
            "start": True,
            "plan": [
                {
                    "ref": "review",
                    "title": "Review",
                    "acceptance_criteria": ["Reviewed"],
                    "required": True,
                    "description": "",
                    "priority": "medium",
                    "depends_on": [],
                }
            ],
        },
    )["state"]
    checklist_id = state["checklist_id"]
    target = {"checklist_id": checklist_id, "task_id": "T-001"}
    store.call(
        "checklist_update",
        {
            **target,
            "request_id": str(uuid4()),
            "expect_revision": 1,
            "action": "start",
            "method": "Inspect projections",
        },
    )
    store.call(
        "checklist_complete",
        {
            **target,
            "request_id": str(uuid4()),
            "expect_revision": 2,
            "outcome": "completed",
            "result": "Verified",
            "evidence": ["paired files"],
        },
    )
    return store, checklist_id


def finalize(store, checklist_id):
    return store.call(
        "checklist_finalize",
        {
            "checklist_id": checklist_id,
            "request_id": str(uuid4()),
            "expect_revision": 3,
        },
    )


def projection_bytes(directory):
    return tuple(
        (directory / name).read_bytes() for name in ("report.md", "state.json")
    )


def test_older_revision_publishes_last(ready_to_finalize, monkeypatch):
    store, checklist_id = ready_to_finalize
    old_at_rename = Event()
    release_old = Event()
    rename = Path.rename

    def delay_old(source, target):
        if target.name == "3":
            old_at_rename.set()
            assert release_old.wait(10)
        return rename(source, target)

    monkeypatch.setattr(Path, "rename", delay_old)
    with ThreadPoolExecutor(max_workers=1) as pool:
        old = pool.submit(publish, store, checklist_id)
        try:
            assert old_at_rename.wait(10)
            final = finalize(store, checklist_id)
            current = publish(store, checklist_id)
            current_pair = projection_bytes(current)
        finally:
            release_old.set()
        old_path = old.result(timeout=10)
    assert old_path != current
    assert json.loads(projection_bytes(old_path)[1])["checklist"]["revision"] == 3
    assert projection_bytes(current) == current_pair
    assert digest(current_pair[0].decode("utf-8")) == final["report_hash"]
    assert diagnose(store.path, store.project_id)["projection_stale"] == []


@pytest.mark.parametrize("stage", ["fsync", "rename"])
def test_projection_publication_failure(ready_to_finalize, monkeypatch, stage):
    store, checklist_id = ready_to_finalize
    old = publish(store, checklist_id)
    previous_pair = projection_bytes(old)
    revision = old.parent / "4"

    def fail(*args):
        if stage == "rename":
            raise PermissionError(13, "simulated sharing violation", revision, 32)
        raise OSError("interrupted while writing staged pair")

    with monkeypatch.context() as patch:
        if stage == "rename":
            patch.setattr(Path, "rename", fail)
        else:
            patch.setattr("checklist_llm_mcp.projection.os.fsync", fail)
        final = finalize(store, checklist_id)
        with pytest.raises(OSError):
            publish(store, checklist_id)
    assert not revision.exists()
    assert projection_bytes(old) == previous_pair
    assert diagnose(store.path, store.project_id)["projection_stale"] == [
        {"checklist_id": checklist_id, "revision": 4}
    ]
    assert publish(store, checklist_id) == revision
    assert digest(projection_bytes(revision)[0].decode("utf-8")) == final["report_hash"]
    assert diagnose(store.path, store.project_id)["projection_stale"] == []


@pytest.mark.parametrize("name", ["report.md", "state.json"])
def test_invalid_projection_is_preserved_until_quarantined(
    ready_to_finalize, name, tmp_path
):
    store, checklist_id = ready_to_finalize
    finalize(store, checklist_id)
    revision = publish(store, checklist_id)
    expected = projection_bytes(revision)
    original = (revision / name).read_bytes()
    (revision / name).write_bytes(b"!" * len(original))
    invalid = projection_bytes(revision)
    assert diagnose(store.path, store.project_id)["projection_stale"] == [
        {"checklist_id": checklist_id, "revision": 4}
    ]
    with pytest.raises(OSError):
        publish(store, checklist_id)
    assert projection_bytes(revision) == invalid
    revision.rename(tmp_path / "quarantined")
    assert projection_bytes(publish(store, checklist_id)) == expected
    assert diagnose(store.path, store.project_id)["projection_stale"] == []


def test_process_exit_before_projection_rename(ready_to_finalize):
    store, checklist_id = ready_to_finalize
    old = publish(store, checklist_id)
    previous_pair = projection_bytes(old)
    final = finalize(store, checklist_id)
    old_path = old.parent / "4"
    # Finalize may already have published; move that pair out of the way first.
    expected = projection_bytes(old_path)
    old_path.rename(old.parent / "control")
    child = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import os, sys; from pathlib import Path;"
                "from checklist_llm_mcp.core import Store;"
                "from checklist_llm_mcp.projection import publish;"
                "Path.rename = lambda *args: os._exit(17);"
                "publish(Store(Path(sys.argv[1]), sys.argv[2]), sys.argv[3])"
            ),
            str(store.path),
            store.project_id,
            checklist_id,
        ],
        timeout=15,
        check=False,
    )
    assert child.returncode == 17
    assert not old_path.exists()
    assert projection_bytes(old) == previous_pair
    assert diagnose(store.path, store.project_id)["projection_stale"] == [
        {"checklist_id": checklist_id, "revision": 4}
    ]
    assert projection_bytes(publish(store, checklist_id)) == expected
    assert digest(expected[0].decode("utf-8")) == final["report_hash"]


def test_empty_projection_revision_is_not_replaced(ready_to_finalize, monkeypatch):
    store, checklist_id = ready_to_finalize
    revision = publish(store, checklist_id)
    for file in revision.iterdir():
        file.unlink()

    def reject_rename(*args):
        pytest.fail("Existing empty revision must be rejected before attempting rename")

    monkeypatch.setattr(Path, "rename", reject_rename)
    with pytest.raises(FileExistsError, match="Projection revision exists"):
        publish(store, checklist_id)
    assert list(revision.iterdir()) == []
