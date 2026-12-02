"""Verify two independent stdio servers and a native Windows rename failure."""

import asyncio
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from fastmcp import Client
from fastmcp.client.transports import StdioTransport


async def concurrency(root: Path) -> None:
    project = str(uuid4())

    def connect():
        return Client(StdioTransport(sys.executable, [
            "-m", "checklist_llm_mcp", "--data-dir", str(root),
            "--project-id", project,
        ], keep_alive=False), timeout=30)

    async with connect() as first:
        initial = await first.call_tool("checklist_llm", {
            "action": "init", "request_id": str(uuid4()), "expect_revision": 0,
            "goal": "Check concurrent start",
            "plan": [{"ref": ref, "title": ref, "acceptance_criteria": ["Done"]}
                     for ref in ("first", "second")],
        })
        identity = initial.structured_content["state"]["checklist_id"]
        requests = [{
            "checklist_id": identity, "expect_revision": 1, "request_id": str(uuid4()),
            "task_id": task, "action": "start", "method": "Verify in a test sandbox",
        } for task in ("T-001", "T-002")]
        async with connect() as second:
            responses = await asyncio.gather(*(
                client.call_tool("checklist_update", args, raise_on_error=False)
                for client, args in zip((first, second), requests, strict=True)
            ))
            assert sum(response.is_error for response in responses) == 1
            winner = int(responses[0].is_error)
            assert json.loads(responses[1 - winner].content[0].text)["code"] == "E_CONFLICT"
    async with connect() as restarted:
        replay = await restarted.call_tool("checklist_update", requests[winner])
        assert replay.structured_content == responses[winner].structured_content
        read = await restarted.call_tool("checklist_get", {"checklist_id": identity})
        state = read.structured_content["state"]
        assert state["revision"] == 2 and state["counts"]["in_progress"] == 1
    print("Two stdio processes: one start, one E_CONFLICT; replay identical after restart")


def sharing(root: Path) -> None:
    if os.name != "nt":
        print("Native sharing probe skipped: Windows only")
        return
    import win32con
    import win32file

    directory = root / "rename-source"
    directory.mkdir()
    document = directory / "report.md"
    document.write_text("test fixture", encoding="utf-8")
    handle = win32file.CreateFile(
        str(document), win32con.GENERIC_READ, win32con.FILE_SHARE_READ,
        None, win32con.OPEN_EXISTING, win32con.FILE_ATTRIBUTE_NORMAL, None,
    )
    try:
        directory.rename(root / "rename-destination")
    except OSError as error:
        print(f"Native directory rename while child open: WinError {error.winerror}")
    else:
        print("Native directory rename while child open succeeded")
    finally:
        handle.Close()


if __name__ == "__main__":
    with TemporaryDirectory(dir=Path("tmp").resolve()) as directory:
        root = Path(directory)
        asyncio.run(concurrency(root))
        sharing(root)
