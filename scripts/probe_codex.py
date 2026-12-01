"""Verify the installed Codex app-server's direct MCP integration."""

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from checklist_llm_mcp.core import Store


def main(executable, scratch):
    with TemporaryDirectory(dir=scratch) as root:
        root = Path(root).resolve()
        project = str(uuid4())
        data = root / "data"
        path = data / "projects" / project / "checklist.sqlite3"
        data.mkdir(mode=0o700)
        path.parent.parent.mkdir(mode=0o700)
        path.parent.mkdir(mode=0o700)
        store = Store(path, project)
        path.chmod(0o600)
        expected = store.call(
            "checklist_llm",
            {
                "action": "init",
                "goal": "Read existing checklist",
                "start": True,
                "expect_revision": 0,
                "request_id": str(uuid4()),
                "plan": [
                    {
                        "ref": "verify",
                        "title": "Verify",
                        "description": "",
                        "priority": "medium",
                        "required": True,
                        "acceptance_criteria": ["Read unchanged revision"],
                        "depends_on": [],
                    }
                ],
            },
        )["state"]
        args = [
            "-m",
            "checklist_llm_mcp",
            "--data-dir",
            str(data),
            "--project-id",
            project,
        ]
        (root / "config.toml").write_text(
            f"[projects.{json.dumps(str(root))}]\ntrust_level = 'trusted'\n"
            f"[mcp_servers.checklist]\ncommand = {json.dumps(sys.executable)}\n"
            f"args = {json.dumps(args)}\n",
            encoding="utf-8",
        )
        env = os.environ | {"CODEX_HOME": str(root)}
        with subprocess.Popen(
            [executable, "app-server", "--stdio"],
            cwd=root,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        ) as process:
            sequence = 0

            def rpc(method, params, *, notify=False):
                nonlocal sequence
                message = {"method": method, "params": params}
                if not notify:
                    sequence += 1
                    message["id"] = sequence
                process.stdin.write(json.dumps(message) + "\n")
                process.stdin.flush()
                if notify:
                    return None
                for line in process.stdout:
                    response = json.loads(line)
                    if response.get("id") == sequence:
                        assert "error" not in response, response
                        return response["result"]
                raise RuntimeError(f"Codex closed the connection during {method}")

            try:
                rpc(
                    "initialize",
                    {"clientInfo": {"name": "checklist-probe", "version": "1"}},
                )
                rpc("initialized", {}, notify=True)
                thread = rpc("thread/start", {"cwd": str(root), "ephemeral": True})
                thread_id = thread["thread"]["id"]
                status = rpc("mcpServerStatus/list", {"threadId": thread_id})
                server = next(
                    item for item in status["data"] if item["name"] == "checklist"
                )
                assert set(server["tools"]) == {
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
                }, server
                for tool, arguments in (
                    ("checklist_llm", {"action": "resume"}),
                    ("checklist_get", {"checklist_id": expected["checklist_id"]}),
                ):
                    response = rpc(
                        "mcpServer/tool/call",
                        {
                            "threadId": thread_id,
                            "server": "checklist",
                            "tool": tool,
                            "arguments": arguments,
                        },
                    )
                    assert not response.get("isError"), response
                    value = response.get("structuredContent") or json.loads(
                        response["content"][0]["text"]
                    )
                    assert value["state"] == expected, value
                print(
                    "Codex discovered eight tools; resume/get read the existing revision."
                )
            finally:
                process.terminate()


if __name__ == "__main__":
    main(*sys.argv[1:])
