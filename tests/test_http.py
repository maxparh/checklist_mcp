import asyncio
import os
import socket
import subprocess
import sys
import time
from uuid import uuid4

import httpx2 as httpx
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport


def test_http_transport_restart_and_scope(tmp_path):
    project = str(uuid4())
    other_project = str(uuid4())
    token = "local-http-test-token-1234567"
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    url = f"{base}/mcp"
    checklist_id = ""

    async def verify(project_id, create):
        nonlocal checklist_id
        transport = StreamableHttpTransport(
            url, headers={"Authorization": f"Bearer {token}"}
        )
        async with Client(transport) as client:
            assert len(await client.list_tools()) == 8
            result = await client.call_tool("checklist_llm", {"action": "resume"})
            assert result.data["project_id"] == project_id
            if create:
                result = await client.call_tool(
                    "checklist_llm",
                    {
                        "action": "init",
                        "goal": "Check HTTP",
                        "expect_revision": 0,
                        "request_id": str(uuid4()),
                        "plan": [
                            {
                                "ref": "check",
                                "title": "Check",
                                "acceptance_criteria": ["OK"],
                            }
                        ],
                    },
                )
                checklist_id = result.data["state"]["checklist_id"]
            else:
                result = await client.call_tool(
                    "checklist_get",
                    {"checklist_id": checklist_id},
                    raise_on_error=False,
                )
                assert result.is_error == (project_id != project)

    for selected, create in ((project, True), (project, False), (other_project, False)):
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "checklist_llm_mcp",
                "--data-dir",
                str(tmp_path / "data"),
                "--project-id",
                selected,
                "serve",
                "--transport",
                "http",
                "--port",
                str(port),
            ],
            env={**os.environ, "CHECKLIST_LLM_MCP_HTTP_TOKEN": token},
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        try:
            with httpx.Client(timeout=1, trust_env=False) as http:
                deadline = time.monotonic() + 15
                while True:
                    try:
                        if http.get(f"{base}/health").status_code == 200:
                            break
                    except httpx.TransportError:
                        pass
                    assert process.poll() is None and time.monotonic() < deadline
                    time.sleep(0.1)
                assert (
                    http.get(
                        f"{base}/health", headers={"Origin": "https://invalid.example"}
                    ).status_code
                    == 403
                )
                assert (
                    http.get(
                        f"{base}/health", headers={"Host": "invalid.example"}
                    ).status_code
                    == 403
                )
                unauthorized = http.post(url, json={})
                assert (
                    unauthorized.status_code == 401
                    and "Bearer" in unauthorized.headers["www-authenticate"]
                )
                assert (
                    http.post(url, content=b"x" * (2 * 1024 * 1024 + 1)).status_code
                    == 413
                )
                if create:
                    initialization = (
                        b'{"jsonrpc":"2.0","id":1,"method":"initialize","params":'
                        b'{"protocolVersion":"2025-11-25","capabilities":{},'
                        b'"clientInfo":{"name":"size-test","version":"1"}}}'
                    )
                    headers = {
                        "Authorization": f"Bearer {token}",
                        "Content-Type": "application/json",
                        "Accept": "application/json, text/event-stream",
                    }
                    for offset, expected in ((-1, 200), (0, 200), (1, 413)):
                        size = 2 * 1024 * 1024 + offset
                        body = initialization.ljust(size, b" ")
                        assert (
                            http.post(url, content=body, headers=headers).status_code
                            == expected
                        )
            asyncio.run(verify(selected, create))
        finally:
            process.terminate()
            stdout, stderr = process.communicate(timeout=10)
            assert token.encode() not in stdout + stderr
