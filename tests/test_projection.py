import json
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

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
