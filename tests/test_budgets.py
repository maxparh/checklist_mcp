import asyncio
import json
from uuid import uuid4

import pytest
from fastmcp import Client

from checklist_llm_mcp.core import Failure, Store, canonical
from checklist_llm_mcp.server import create_server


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
                for i in range(199)
            ],
        },
    )
    assert len(canonical(response).encode()) <= 6 * 1024
    target = {"checklist_id": response["state"]["checklist_id"]}
    extra = {
        "ref": "last",
        "title": "Last",
        "description": "",
        "priority": "medium",
        "required": True,
        "acceptance_criteria": ["OK"],
        "depends_on": [],
    }
    arguments = target | {
        "request_id": str(uuid4()),
        "expect_revision": 1,
        "tasks": [extra],
    }
    assert store.call("checklist_add", arguments)["state"]["counts"]["pending"] == 200
    with pytest.raises(Failure, match="task limit"):
        store.call(
            "checklist_add",
            arguments
            | {
                "request_id": str(uuid4()),
                "expect_revision": 2,
                "tasks": [extra | {"ref": "overflow"}],
            },
        )
    ready = store.call("checklist_next", {**target, "max_tasks": 10})
    assert ready["state"]["revision"] == 2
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


def test_unicode_tool_input_boundaries_are_atomic(tmp_path):
    store = Store(tmp_path / "store.db", str(uuid4()))

    async def scenario():
        async with Client(create_server(store)) as client:

            async def call(tool, args, expected_error=False):
                reply = await client.call_tool(
                    "checklist_" + tool, args, raise_on_error=False
                )
                payload = json.loads(reply.content[0].text)
                assert reply.is_error == expected_error, payload
                if expected_error:
                    assert payload["code"] == "E_INPUT"
                return payload

            for offset in (-1, 0):
                project = await call("llm", {"action": "resume"})
                revision = project["project_revision"]
                plan = {
                    "ref": "sample",
                    "title": "界" * (120 + offset),
                    "description": "界" * (1000 + offset),
                    "acceptance_criteria": ["界" * (240 + offset)] * (5 + offset),
                }
                create = {
                    "action": "init",
                    "expect_revision": revision,
                    "request_id": str(uuid4()),
                    "goal": "界" * (1000 + offset),
                    "plan": [plan],
                }
                for field, invalid in (
                    ("title", "界" * 121),
                    ("description", "界" * 1001),
                    ("acceptance_criteria", ["界" * 241]),
                    ("acceptance_criteria", ["OK"] * 6),
                ):
                    await call(
                        "llm", create | {"plan": [plan | {field: invalid}]}, True
                    )
                await call("llm", create | {"goal": "界" * 1001}, True)
                created = await call("llm", create)
                target = {"checklist_id": created["state"]["checklist_id"]}
                start = target | {
                    "task_id": "T-001",
                    "action": "start",
                    "method": "界" * (1000 + offset),
                    "request_id": str(uuid4()),
                    "expect_revision": 1,
                }
                await call("update", start | {"method": "界" * 1001}, True)
                await call("update", start)
                complete = target | {
                    "task_id": "T-001",
                    "outcome": "completed",
                    "result": "界" * (2000 + offset),
                    "evidence": ["界" * (400 + offset)] * (10 + offset),
                    "request_id": str(uuid4()),
                    "expect_revision": 2,
                }
                await call("complete", complete | {"result": "界" * 2001}, True)
                await call("complete", complete | {"evidence": ["界" * 401]}, True)
                await call("complete", complete | {"evidence": ["OK"] * 11}, True)
                await call("complete", complete)
                close = target | {
                    "summary": "界" * (2000 + offset),
                    "request_id": str(uuid4()),
                    "expect_revision": 3,
                }
                await call("finalize", close | {"summary": "界" * 2001}, True)
                await call("finalize", close)

    asyncio.run(scenario())
