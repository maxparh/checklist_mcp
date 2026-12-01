import asyncio
import hashlib
import json
import sqlite3
import sys
from contextlib import closing
from uuid import uuid4

import pytest
from fastmcp import Client
from fastmcp.client.transports import StdioTransport
from jsonschema import Draft202012Validator

TOOLS = {
    "checklist_llm",
    "checklist_get",
    "checklist_next",
    "checklist_add",
    "checklist_update",
    "checklist_complete",
    "checklist_finalize",
    "checklist_export",
}


def spec(ref, *dependencies):
    return {
        "ref": ref,
        "title": ref,
        "acceptance_criteria": ["Verified"],
        "depends_on": dependencies,
    }


@pytest.mark.parametrize("mode", ["2026-07-28", "legacy"])
def test_stdio_lifecycle(tmp_path, mode):
    project_id = str(uuid4())
    documents = {}
    for label in ("inventory", "review", "summarize"):
        document = tmp_path / f"{label}.txt"
        document.write_text(f"{label}: verified\n", encoding="utf-8")
        documents[label] = document

    def connect():
        return Client(
            StdioTransport(
                sys.executable,
                [
                    "-m",
                    "checklist_llm_mcp",
                    "--project-id",
                    project_id,
                    "--data-dir",
                    str(tmp_path),
                ],
                keep_alive=False,
            ),
            mode=mode,
            timeout=15,
        )

    async def scenario():
        contracts = {}

        async def call(client, tool, error=None, **args):
            result = await client.call_tool(tool, args, raise_on_error=False)
            assert result.is_error == bool(error), result.content
            text = json.loads(result.content[0].text)
            if error:
                assert text["code"] == error, text
                return text["details"]
            payload = result.structured_content or text
            assert payload == text
            Draft202012Validator(contracts[tool]).validate(payload)
            return payload

        async with connect() as client:
            assert client.protocol_version
            contracts.update(
                {tool.name: tool.output_schema for tool in await client.list_tools()}
            )
            assert contracts.keys() == TOOLS
            project = await call(client, "checklist_llm", action="resume")
            assert project == {
                "project_id": project_id,
                "project_revision": 0,
                "found": False,
                "items": [],
            }
            init = {
                "action": "init",
                "request_id": str(uuid4()),
                "expect_revision": 0,
                "goal": "Check three local documents",
                "plan": [
                    spec("inventory"),
                    spec("review", "inventory"),
                    spec("summarize", "review"),
                ],
            }
            created = await call(client, "checklist_llm", **init)
            assert await call(client, "checklist_llm", **init, start=True) == created
            await call(
                client,
                "checklist_llm",
                "E_IDEMPOTENCY",
                **{**init, "goal": "Different goal"},
            )
            checklist_id = created["state"]["checklist_id"]
            revision = created["state"]["revision"]

            def at_revision(**params):
                return {
                    "checklist_id": checklist_id,
                    "expect_revision": revision,
                    "request_id": str(uuid4()),
                    **params,
                }

            tasks = await call(client, "checklist_get", checklist_id=checklist_id)
            ids = [task["id"] for task in tasks["items"]]
            assert ids == ["T-001", "T-002", "T-003"]
            assert all(task["status"] == "pending" for task in tasks["items"])
            denied = await call(
                client, "checklist_finalize", "E_FINALIZE", **at_revision()
            )
            assert denied["total"] == 3
            await call(
                client,
                "checklist_finalize",
                "E_INPUT",
                **at_revision(allow_failed=True),
            )
            await call(
                client,
                "checklist_add",
                "E_DEPENDENCY",
                **at_revision(tasks=[spec("valid"), spec("invalid", "unknown")]),
            )
            assert (
                await call(client, "checklist_get", checklist_id=checklist_id) == tasks
            )
            await call(
                client,
                "checklist_update",
                "E_DEPENDENCY",
                **at_revision(action="start", task_id=ids[1], method="Review"),
            )
            await call(
                client,
                "checklist_update",
                "E_INPUT",
                **at_revision(action="start", task_id=ids[0]),
            )
            await call(
                client,
                "checklist_complete",
                "E_STATE",
                **at_revision(task_id=ids[0], outcome="skipped", reason="Bypass"),
            )
            first = await call(
                client,
                "checklist_update",
                **at_revision(
                    action="start", task_id=ids[0], method="Read local files"
                ),
            )
            revision = first["state"]["revision"]
            await call(client, "checklist_finalize", "E_FINALIZE", **at_revision())
            await call(
                client,
                "checklist_complete",
                "E_INPUT",
                **at_revision(task_id=ids[0], outcome="completed", result="Checked"),
            )
            await call(
                client,
                "checklist_update",
                "E_CONFLICT",
                **at_revision(
                    action="block",
                    task_id=ids[0],
                    reason="Stale write",
                    expect_revision=1,
                ),
            )

        async with connect() as client:
            recovered = await call(client, "checklist_llm", action="resume")
            assert recovered["state"] == first["state"]
            work = await call(client, "checklist_next", checklist_id=checklist_id)
            assert work["mode"] == "working"
            evidence_by_task = {}
            for index, (task_id, document) in enumerate(
                zip(ids, documents.values(), strict=True)
            ):
                if index:
                    work = await call(
                        client, "checklist_next", checklist_id=checklist_id
                    )
                    assert work["mode"] == "ready" and [
                        task["id"] for task in work["tasks"]
                    ] == [task_id]
                    started = await call(
                        client,
                        "checklist_update",
                        **at_revision(
                            action="start", task_id=task_id, method="Read local files"
                        ),
                    )
                    assert started["task_status"] == "in_progress"
                    revision = started["state"]["revision"]
                raw = document.read_bytes()
                assert raw.decode().strip() == f"{document.stem}: verified"
                evidence_by_task[task_id] = [
                    f"{document.name}: sha256={hashlib.sha256(raw).hexdigest()}"
                ]
                complete = await call(
                    client,
                    "checklist_complete",
                    **at_revision(
                        task_id=task_id,
                        outcome="completed",
                        result="Checked",
                        evidence=evidence_by_task[task_id],
                    ),
                )
                assert complete["task_status"] == "completed"
                revision = complete["state"]["revision"]
            gate = await call(client, "checklist_next", checklist_id=checklist_id)
            assert gate["done"] and gate["mode"] == "done"
            finalize = at_revision(summary="Three documents checked")
            final = await call(client, "checklist_finalize", **finalize)
            assert final["state"]["status"] == "completed"
            assert final["state"]["revision"] == 8

        async with connect() as client:
            assert await call(client, "checklist_finalize", **finalize) == final
            project = await call(client, "checklist_llm", action="resume")
            assert not project["found"] and project["project_revision"] == 2
            assert project["items"] == [
                {"checklist_id": checklist_id, "revision": 8, "status": "completed"},
            ]
            recovered = await call(
                client, "checklist_llm", action="resume", checklist_id=checklist_id
            )
            assert recovered["state"] == final["state"]
            task = await call(
                client, "checklist_get", checklist_id=checklist_id, task_id=ids[0]
            )
            assert task["task"]["evidence_json"] == evidence_by_task[ids[0]]
            report = await call(
                client, "checklist_export", checklist_id=checklist_id, format="markdown"
            )
            assert (
                hashlib.sha256(report["content"].encode()).hexdigest()
                == final["report_hash"]
            )
            resource = await client.read_resource(f"checklist://{checklist_id}/report")
            assert resource[0].text == report["content"]

    asyncio.run(scenario())
    with closing(
        sqlite3.connect(tmp_path / "projects" / project_id / "checklist.sqlite3")
    ) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute("SELECT COUNT(*) FROM event").fetchone() == (8,)
        assert db.execute("SELECT COUNT(*) FROM receipt").fetchone() == (8,)
