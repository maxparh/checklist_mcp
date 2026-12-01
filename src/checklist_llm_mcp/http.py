import re
from collections.abc import Collection

import uvicorn
from fastmcp.server.auth import StaticTokenVerifier
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .core import Failure, Store
from .server import create_server

HTTP_LIMIT = 2 * 1024 * 1024


class RequestGuard:
    def __init__(
        self, app: ASGIApp, hosts: Collection[bytes], origins: Collection[bytes]
    ):
        self.app = app
        self.hosts = hosts
        self.origins = origins

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = scope["headers"]
        hosts = [value.lower() for key, value in headers if key == b"host"]
        origins = [value for key, value in headers if key == b"origin"]
        if (
            len(hosts) != 1
            or hosts[0] not in self.hosts
            or (origins and (len(origins) != 1 or origins[0] not in self.origins))
        ):
            await Response(status_code=403)(scope, receive, send)
            return
        if scope["path"] == "/health" and scope["method"] == "GET":
            await JSONResponse({"status": "ok"})(scope, receive, send)
            return
        body = bytearray()
        if scope["method"] == "POST":
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                chunk = message.get("body", b"")
                if len(body) + len(chunk) > HTTP_LIMIT:
                    await Response(status_code=413)(scope, receive, send)
                    return
                body.extend(chunk)
                if not message.get("more_body"):
                    break
        delivered = scope["method"] != "POST"

        async def replay() -> Message:
            nonlocal delivered
            if delivered:
                return await receive()
            delivered = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, replay, send)


def serve_http(
    store: Store,
    token: str,
    host: str,
    port: int,
    allowed_hosts: list[str],
    allowed_origins: list[str],
    allow_remote: bool,
) -> None:
    if not re.fullmatch(r"[A-Za-z0-9._~+/-]{24,512}={0,2}", token):
        raise Failure(
            "E_INPUT",
            "HTTP requires a strong bearer token in CHECKLIST_LLM_MCP_HTTP_TOKEN",
        )
    if host not in {"127.0.0.1", "::1", "localhost"} and (
        not allow_remote or not allowed_hosts
    ):
        raise Failure(
            "E_INPUT",
            "Non-loopback HTTP requires --allow-remote and explicit --allowed-host",
        )
    authorities = [host if ":" not in host else f"[{host}]"]
    if host in {"127.0.0.1", "::1", "localhost"}:
        authorities.append("localhost")
    hosts = allowed_hosts or [
        value for name in authorities for value in (name, f"{name}:{port}")
    ]
    origins = allowed_origins or [f"http://{name}:{port}" for name in authorities]
    auth = StaticTokenVerifier(
        {token: {"client_id": store.project_id, "scopes": ["checklist"]}},
        required_scopes=["checklist"],
    )
    app = create_server(store, auth=auth).http_app(
        path="/mcp",
        stateless_http=True,
        json_response=True,
        host_origin_protection=False,
    )
    uvicorn.run(
        RequestGuard(
            app,
            {value.lower().encode("ascii") for value in hosts},
            {value.encode("ascii") for value in origins},
        ),
        host=host,
        port=port,
        proxy_headers=False,
        access_log=False,
    )
