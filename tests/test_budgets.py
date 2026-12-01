from uuid import uuid4

from checklist_llm_mcp.core import Store, canonical


def test_large_plan_next_and_pagination(tmp_path):
    store = Store(tmp_path / "store.db", str(uuid4()))
    response = store.call(
        "checklist_llm",
        {
            "action": "init",
            "request_id": str(uuid4()),
            "expect_revision": 0,
            "goal": "Bounded navigation",
            "start": True,
            "plan": [
                {
                    "ref": f"task{i}",
                    "title": f"{i:03}" + "\x01" * 117,
                    "description": "д" * 1000,
                    "priority": "medium",
                    "required": True,
                    "acceptance_criteria": ["OK"],
                    "depends_on": [],
                }
                for i in range(200)
            ],
        },
    )
    assert len(canonical(response).encode()) <= 6 * 1024
    target = {"checklist_id": response["state"]["checklist_id"]}
    ready = store.call("checklist_next", {**target, "max_tasks": 10})
    assert 0 < len(ready["tasks"]) < 10
    assert ready["tasks"][0]["id"] == "T-001"
    assert len(canonical(ready).encode()) <= 4 * 1024
    after = 0
    ids = []
    while True:
        page = store.call("checklist_get", {**target, "after": after, "view": "tasks"})
        assert len(page["items"]) <= 10
        assert len(canonical(page).encode()) <= 64 * 1024
        ids.extend(row["id"] for row in page["items"])
        if "next_after" not in page:
            break
        after = page["next_after"]
    assert ids == [f"T-{i:03}" for i in range(1, 201)]
