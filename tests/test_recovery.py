import sqlite3
import subprocess
import sys
from uuid import uuid4

import pytest

from checklist_llm_mcp.__main__ import database_path
from checklist_llm_mcp.core import Failure, Store


def test_process_exit_rolls_back_uncommitted_database(tmp_path):
    project = str(uuid4())
    store = Store(tmp_path / "store.db", project)
    with store.transaction(write=True) as db:
        db.execute("UPDATE project_state SET project_revision=3")
    child = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import os, sqlite3, sys;"
                "db=sqlite3.connect(sys.argv[1]);"
                "db.execute('BEGIN IMMEDIATE');"
                "db.execute('UPDATE project_state SET project_revision=99');"
                "os._exit(17)"
            ),
            str(store.path),
        ],
        check=False,
    )
    assert child.returncode == 17
    reopened = Store(store.path, project)
    assert reopened.call("checklist_llm", {"action": "resume"})["project_revision"] == 3
    with reopened.transaction(write=True) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
            db.execute("UPDATE project_state SET open_checklist_id=?", (str(uuid4()),))
    with pytest.raises(Failure, match="identity"):
        Store(store.path, str(uuid4()))
    with reopened.transaction(write=True) as db:
        db.execute("PRAGMA user_version=9")
    with pytest.raises(Failure, match="Unsupported database version"):
        Store(store.path, project)


def test_database_path_rejects_linked_sidecar(tmp_path):
    project = str(uuid4())
    path = database_path(tmp_path.resolve() / "data", project)
    external = tmp_path / "outside"
    external.touch()
    link = path.with_name(path.name + "-wal")
    try:
        link.symlink_to(external)
    except OSError as exc:
        pytest.skip(
            f"Symlinks unavailable in this environment: {exc.winerror if sys.platform == 'win32' else exc.errno}"
        )
    with pytest.raises(Failure, match="Symlinks and junctions"):
        database_path(tmp_path.resolve() / "data", project)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows junction")
def test_database_path_rejects_junction(tmp_path):
    root = tmp_path / "data"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    junction = root / "projects"
    result = subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(junction), str(outside)],
        capture_output=True,
        check=False,
    )
    if result.returncode:
        pytest.skip(f"Junction unavailable: mklink exited {result.returncode}")
    try:
        assert junction.is_junction()
        with pytest.raises(Failure, match="Symlinks and junctions"):
            database_path(root, str(uuid4()))
        assert list(outside.iterdir()) == []
    finally:
        junction.rmdir()


@pytest.mark.parametrize("project", ["../outside", r"..\outside", "CON", "a/b"])
def test_cli_rejects_non_uuid_project_path(tmp_path, project):
    root = tmp_path / "data"
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "checklist_llm_mcp",
            "--data-dir",
            str(root),
            "--project-id",
            project,
            "doctor",
        ],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert result.returncode == 2
    assert "expected a lowercase canonical UUID" in result.stderr
    assert not root.exists()
