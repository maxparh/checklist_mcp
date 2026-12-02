"""Independent lifecycle and Markdown check with the installed package."""

import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from fastmcp import Client
from jsonschema import Draft202012Validator

from checklist_llm_mcp.core import Store
from checklist_llm_mcp.projection import publish
from checklist_llm_mcp.server import create_server


async def review(root: Path, evidence: Path) -> None:
    store = Store(root / "test.sqlite3", str(uuid4()))
    async with Client(create_server(store)) as client:
        tools = {tool.name: tool for tool in await client.list_tools()}
        assert set(tools) == {
            "checklist_llm", "checklist_get", "checklist_next", "checklist_add",
            "checklist_update", "checklist_complete", "checklist_finalize",
            "checklist_export",
        }

        async def call(name, error=None, **args):
            response = await client.call_tool(
                name, args, raise_on_error=False
            )
            if error:
                assert response.is_error, (name, response)
                assert json.loads(response.content[0].text)["code"] == error
                return
            assert not response.is_error, (name, response)
            data = response.structured_content
            Draft202012Validator(tools[name].output_schema).validate(data)
            return data

        project = await call("checklist_llm", action="resume")
        initial = await call(
            "checklist_llm", action="init", request_id=str(uuid4()),
            expect_revision=project["project_revision"], goal="Проверка трёх файлов",
            plan=[
                {"ref": "a", "title": "Сверить файл α",
                 "description": "Сравнить с контрольной копией из каталога beta.",
                 "acceptance_criteria": ["Совпадение подтверждено"]},
                {"ref": "b", "title": "Проверить файл β",
                 "acceptance_criteria": ["Проверка сделана"], "depends_on": ["a"]},
                {"ref": "c", "title": "Проверить файл γ",
                 "acceptance_criteria": ["Проверка сделана"], "depends_on": ["b"]},
            ],
        )
        identity = initial["state"]["checklist_id"]
        revision = initial["state"]["revision"]

        async def mutation(name, error=None, **args):
            nonlocal revision
            data = await call(
                name, error, checklist_id=identity, expect_revision=revision,
                request_id=str(uuid4()), **args,
            )
            if error:
                unchanged = await call("checklist_get", checklist_id=identity)
                assert unchanged["state"]["revision"] == revision
            else:
                revision = data["state"]["revision"]
            return data

        async def capture(label):
            data = await call("checklist_export", checklist_id=identity, format="markdown")
            directory = publish(store, identity)
            document = (directory / "report.md").read_bytes()
            assert document == data["content"].encode()
            (evidence / f"{label}.md").write_bytes(document)

        async def round_trip(label, error=None):
            snapshot = await call("checklist_export", checklist_id=identity, format="json")
            destination = Store(root / f"{label}.sqlite3", store.project_id)
            async with Client(create_server(destination)) as restored:
                target = await restored.call_tool("checklist_llm", {
                    "action": "import", "expect_revision": 0, "request_id": str(uuid4()),
                    "payload": snapshot["content"],
                }, raise_on_error=False)
                if error:
                    assert target.is_error
                    assert json.loads(target.content[0].text)["code"] == error
                    resumed = await restored.call_tool("checklist_llm", {"action": "resume"})
                    assert not resumed.structured_content["found"]
                    assert resumed.structured_content["project_revision"] == 0
                    print(f"{label}: own snapshot rejected: {target.content[0].text}")
                    return
                assert target.structured_content["state"]["revision"] == revision
                reexport = await restored.call_tool("checklist_export", {
                    "checklist_id": identity, "format": "json",
                })
                assert reexport.structured_content == snapshot
                print(f"{label}: inline MCP round-trip identical")

        await capture("simple")
        await mutation("checklist_finalize", "E_FINALIZE")
        await mutation("checklist_update", "E_DEPENDENCY", action="start",
                       task_id="T-002", method="Сверка")
        await mutation("checklist_update", "E_INPUT", action="start", task_id="T-001")
        await mutation("checklist_llm", "E_STATE", action="replan", remove=["T-001"],
                       tasks=[], reason="Проверка запрета удаления")
        await mutation("checklist_add", tasks=[{
            "ref": "d", "title": "Необязательная проверка", "required": False,
            "acceptance_criteria": ["Результат записан"], "depends_on": ["T-003"],
        }])
        await mutation("checklist_update", action="block", task_id="T-001",
                       reason="Контрольный файл временно недоступен")
        await mutation("checklist_finalize", "E_FINALIZE")
        await capture("blocked")
        await round_trip("before-reopen")
        await mutation("checklist_update", action="reopen", task_id="T-001",
                       reason="Контрольный файл доступен")
        await round_trip("after-reopen", "E_INPUT")
        for task_id in ("T-001", "T-002", "T-003"):
            next_task = await call("checklist_next", checklist_id=identity)
            assert next_task["tasks"][0]["id"] == task_id
            await mutation("checklist_update", action="start", task_id=task_id,
                           method="Сверка контрольной суммы. " * 25)
            await mutation("checklist_finalize", "E_FINALIZE")
            await mutation("checklist_complete", "E_INPUT", task_id=task_id,
                           outcome="completed", result="Совпало", evidence=[])
            await mutation("checklist_complete", task_id=task_id, outcome="completed",
                           result="Контрольные суммы совпали. " * 40,
                           evidence=["review_probe.py — синтетическая фикстура"])
            if task_id == "T-001":
                await capture("partial")
        await mutation("checklist_complete", task_id="T-004", outcome="skipped",
                       reason="Не требуется для приёмки")
        await mutation("checklist_finalize", summary="Синтетический прогон завершён")
        await mutation("checklist_finalize", "E_STATE")
        await capture("completed")
        await round_trip("finalized-after-reopen", "E_INPUT")
        print("Eight tools; successful output schemas; lifecycle, gate and projection checks passed")
        simple = (evidence / "simple.md").read_text(encoding="utf-8")
        print("Task description present:", "контрольной копией из каталога beta" in simple)


if __name__ == "__main__":
    with TemporaryDirectory(dir=Path("tmp").resolve()) as directory:
        asyncio.run(review(Path(directory), Path(__file__).resolve().parent))
