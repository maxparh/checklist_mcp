"""Run from an empty scratch directory using the wheel's Python environment."""

import asyncio
import hashlib
import sys
from pathlib import Path
from uuid import uuid4

from fastmcp import Client
from fastmcp.client.transports import StdioTransport


async def smoke(report_path):
    executable = Path(sys.executable).with_name(
        "checklist-llm-mcp.exe" if sys.platform == "win32" else "checklist-llm-mcp"
    )
    args = ["--project-id", str(uuid4()), "--data-dir", str(Path("data").resolve())]

    def connect():
        return Client(
            StdioTransport(str(executable), args, keep_alive=False), timeout=20
        )

    async def call(client, name, **arguments):
        response = await client.call_tool(f"checklist_{name}", arguments)
        return response.structured_content

    labels = ["inventory", "review", "summary"]
    plan = [
        {
            "ref": label,
            "title": f"Verify {label}",
            "description": f"Read the synthetic {label} fixture.",
            "acceptance_criteria": ["Fixture contains its expected label"],
            "depends_on": labels[index - 1 : index] if index else [],
        }
        for index, label in enumerate(labels)
    ]

    async def finish_next(client, state, label):
        checklist_id = state["checklist_id"]
        next_task = await call(client, "next", checklist_id=checklist_id)
        assert next_task["mode"] == "ready"
        task_id = next_task["tasks"][0]["id"]
        method = "Read fixture and compare its content to the expected label"
        started = await call(
            client,
            "update",
            checklist_id=checklist_id,
            task_id=task_id,
            action="start",
            method=method,
            request_id=str(uuid4()),
            expect_revision=state["revision"],
        )
        assert started["task_status"] == "in_progress"
        fixture = Path(f"{label}.txt")
        expected = f"{label}\n".encode()
        fixture.write_bytes(expected)
        actual = fixture.read_bytes()
        assert actual == expected
        completed = await call(
            client,
            "complete",
            checklist_id=checklist_id,
            task_id=task_id,
            outcome="completed",
            result=f"Verified {fixture.name}",
            evidence=[f"{fixture.name}: sha256={hashlib.sha256(actual).hexdigest()}"],
            request_id=str(uuid4()),
            expect_revision=started["state"]["revision"],
        )
        detail = await call(client, "get", checklist_id=checklist_id, task_id=task_id)
        assert detail["task"]["method"] == method
        assert detail["task"]["status"] == "completed"
        return completed["state"]

    async with connect() as client:
        assert {tool.name for tool in await client.list_tools()} == {
            f"checklist_{name}"
            for name in (
                "llm",
                "get",
                "next",
                "add",
                "update",
                "complete",
                "finalize",
                "export",
            )
        }
        project = await call(client, "llm", action="resume")
        created = await call(
            client,
            "llm",
            action="init",
            goal="Verify three local fixtures",
            plan=plan,
            request_id=str(uuid4()),
            expect_revision=project["project_revision"],
        )
        state = await finish_next(client, created["state"], labels[0])
        assert state["counts"]["completed"] == 1

    async with connect() as client:
        recovered = await call(client, "llm", action="resume")
        assert recovered["state"] == state
        print(f"Restart preserved 1/3 completed at revision {state['revision']}")
        checklist_id = state["checklist_id"]
        first = await call(client, "get", checklist_id=checklist_id, task_id="T-001")
        assert first["task"]["method"] and first["task"]["evidence_json"]
        for label in labels[1:]:
            state = await finish_next(client, state, label)
        assert (await call(client, "next", checklist_id=checklist_id))["done"]
        final = await call(
            client,
            "finalize",
            checklist_id=checklist_id,
            request_id=str(uuid4()),
            expect_revision=state["revision"],
            summary="Verified all three fixtures across a server restart.",
        )
        report = await call(
            client, "export", checklist_id=checklist_id, format="markdown"
        )
        content = report["content"]
        assert final["state"]["status"] == "completed"
        assert content.count("- [x]") == 3 and content.count("Description:") == 3
        assert hashlib.sha256(content.encode()).hexdigest() == final["report_hash"]
        report_path.write_bytes(content.encode())
        print(
            f"Finalized 3/3 at revision {final['state']['revision']}; SHA-256 {final['report_hash']}"
        )


if __name__ == "__main__":
    asyncio.run(smoke(Path(sys.argv[1])))
