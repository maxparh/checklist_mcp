import json
import sqlite3
from functools import partial
from importlib.resources import files
from pathlib import Path

from anyio import to_thread
from fastmcp import FastMCP
from fastmcp.server.auth import AuthProvider
from fastmcp.tools import Tool, ToolResult
from jsonschema import Draft202012Validator
from mcp.types import ToolAnnotations
from pydantic import ConfigDict, Field

from .core import Failure, Object, Store, canonical

INSTRUCTIONS = (
    "When asked to use Checklist LLM, resume the configured project first. Continue the "
    "matching checklist or initialize one with verifiable acceptance criteria. "
    "Use checklist_next to find work, record start and method before doing it, then record "
    "the actual result and evidence. On E_CONFLICT, reread state. When the completion gate "
    "is open, finalize and export Markdown. Share the checklist ID for later sessions."
)
DESCRIPTIONS = {
    "checklist_llm": "Resume, initialize, activate, import, replan or abandon a checklist.",
    "checklist_get": "Read task or event pages, or one task with its execution details.",
    "checklist_next": "Read the current task, ready tasks or blockers without changing state.",
    "checklist_add": "Add a batch of tasks to an open checklist.",
    "checklist_update": "Start, block or reopen a task.",
    "checklist_complete": "Record a completed, failed or skipped task and its supporting details.",
    "checklist_finalize": "Close an active checklist only after the completion gate passes.",
    "checklist_export": "Read the Markdown report, JSON snapshot or JSONL event history.",
}
READ_ONLY = {"checklist_get", "checklist_next", "checklist_export"}


def normalize(args: Object) -> Object:
    normalized = dict(args)
    if normalized.get("action") == "init":
        normalized.setdefault("start", True)
    for key in ("plan", "tasks"):
        if key in normalized:
            normalized[key] = [
                {
                    "description": "",
                    "priority": "medium",
                    "required": True,
                    "depends_on": [],
                    **task,
                }
                for task in normalized[key]
            ]
    return normalized


def has_only_json_integers(value: object) -> bool:
    if isinstance(value, dict):
        return all(has_only_json_integers(item) for item in value.values())
    if isinstance(value, list):
        return all(has_only_json_integers(item) for item in value)
    return not isinstance(value, float)


class ChecklistTool(Tool):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    store: Store = Field(exclude=True, repr=False)

    async def run(self, arguments: Object) -> ToolResult:
        try:
            # Also rejects unpaired surrogates before SQLite or a receipt can see them.
            if len(canonical(arguments).encode("utf-8")) > 2 * 1024 * 1024:
                raise Failure("E_LIMIT", "Tool arguments exceed 2 MiB")
            if not has_only_json_integers(arguments) or not Draft202012Validator(
                self.parameters
            ).is_valid(arguments):
                raise Failure("E_INPUT", "Arguments do not match the tool schema")
            if self.name == "checklist_next":
                arguments = {"max_tasks": 3, **arguments}
            result = await to_thread.run_sync(
                self.store.call, self.name, normalize(arguments)
            )
        except (UnicodeError, ValueError):
            failure = Failure("E_INPUT", "Invalid argument encoding")
        except Failure as exc:
            failure = exc
        except sqlite3.Error as exc:
            busy = (getattr(exc, "sqlite_errorcode", 0) & 255) in (
                sqlite3.SQLITE_BUSY,
                sqlite3.SQLITE_LOCKED,
            )
            failure = Failure(
                "E_BUSY" if busy else "E_STORAGE", "SQLite operation failed"
            )
        else:
            return ToolResult(content=canonical(result), structured_content=result)
        return ToolResult(content=canonical(failure.payload), is_error=True)


def create_server(store: Store, *, auth: AuthProvider | None = None) -> FastMCP:
    server = FastMCP(
        "Checklist LLM", auth=auth, instructions=INSTRUCTIONS, mask_error_details=True
    )
    contract_path = files(__package__).joinpath("mcp-tools.schema.json")
    if not contract_path.is_file():
        # Hatch includes the schema in wheels; editable installs use the checkout.
        contract_path = (
            Path(__file__).resolve().parents[2] / "docs/mcp-tools.schema.json"
        )
    contract = json.loads(contract_path.read_text(encoding="utf-8"))
    definitions = contract["$defs"]
    for entry in contract["oneOf"]:
        specs = entry["properties"]
        name = specs["tool"]["const"]

        def schema(direction: str, specs: Object = specs) -> Object:
            definition = specs[direction]["$ref"].rsplit("/", 1)[-1]
            return {"type": "object", **definitions[definition], "$defs": definitions}

        server.add_tool(
            ChecklistTool(
                name=name,
                description=DESCRIPTIONS[name],
                parameters=schema("input"),
                output_schema=schema("output"),
                annotations=ToolAnnotations(
                    read_only_hint=name in READ_ONLY,
                    destructive_hint=name
                    in {"checklist_llm", "checklist_update", "checklist_complete"},
                    open_world_hint=False,
                    idempotent_hint=True,
                ),
                store=store,
            )
        )

    @server.resource("checklist://policies/agent-policy", mime_type="text/plain")
    def agent_policy() -> str:
        return INSTRUCTIONS

    @server.resource("checklist://{checklist_id}/report", mime_type="text/markdown")
    async def checklist_report(checklist_id: str) -> str:
        export = await to_thread.run_sync(
            partial(
                store.call,
                "checklist_export",
                {"checklist_id": checklist_id, "format": "markdown"},
            )
        )
        return str(export["content"])

    return server
