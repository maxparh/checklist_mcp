import json
import os
import subprocess
import sys
from uuid import uuid4


def test_doctor_does_not_create_or_rewrite_database(tmp_path):
    root = tmp_path / "data"
    project = str(uuid4())
    base = [
        sys.executable,
        "-m",
        "checklist_llm_mcp",
        "--data-dir",
        str(root),
        "--project-id",
        project,
    ]
    env = {
        **os.environ,
        "CHECKLIST_LLM_MCP_HTTP_TOKEN": "private-fixture-token-value-123",
    }
    checked = subprocess.run(
        [*base, "doctor"], env=env, capture_output=True, text=True, check=False
    )
    assert checked.returncode == 1
    assert json.loads(checked.stdout)["storage"] == "missing"
    assert not root.exists()
    subprocess.run(base, input="", capture_output=True, text=True, check=True)
    path = root / "projects" / project / "checklist.sqlite3"
    before = path.read_bytes()
    checked = subprocess.run(
        [*base, "doctor"], env=env, capture_output=True, text=True, check=True
    )
    data = json.loads(checked.stdout)
    assert data["storage"] == "ok" and data["schema_version"] == 1
    assert (
        data["readable"] and data["write_permissions"] and data["components"]["fastmcp"]
    )
    assert path.read_bytes() == before
    assert env["CHECKLIST_LLM_MCP_HTTP_TOKEN"] not in checked.stdout + checked.stderr
    path.write_bytes(b"corrupt test fixture")
    checked = subprocess.run(
        [*base, "doctor"], env=env, capture_output=True, text=True, check=False
    )
    assert checked.returncode == 1
    assert json.loads(checked.stdout)["storage"] == "unavailable_or_invalid"
    assert path.read_bytes() == b"corrupt test fixture"
