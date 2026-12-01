import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import UUID

from platformdirs import user_data_path

from .core import FILE_LIMIT, Failure, Store
from .doctor import diagnose
from .projection import publish
from .server import create_server


def project_uuid(value: str) -> str:
    try:
        if str(UUID(value)) == value:
            return value
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("expected a lowercase canonical UUID")


def revision_number(value: str) -> int:
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("expected an integer revision") from None
    if not 0 <= number < 2**63:
        raise argparse.ArgumentTypeError(
            "revision must be between 0 and 9223372036854775807"
        )
    return number


def database_path(root: Path, project_id: str, *, create: bool = True) -> Path:
    root = Path(os.path.abspath(root.expanduser()))
    directory = root / "projects" / project_id
    path = directory / "checklist.sqlite3"
    private_paths = [root, directory.parent, directory, path]
    private_paths.extend(
        path.with_name(path.name + suffix) for suffix in ("-wal", "-shm", "-journal")
    )
    candidates = [*reversed(root.parents), *private_paths]
    if any(
        candidate.is_symlink() or candidate.is_junction() for candidate in candidates
    ):
        raise Failure(
            "E_STORAGE", "Symlinks and junctions are not supported in database paths"
        )
    if create:
        root.mkdir(parents=True, mode=0o700, exist_ok=True)
        directory.parent.mkdir(mode=0o700, exist_ok=True)
        directory.mkdir(mode=0o700, exist_ok=True)
    if sys.platform != "win32":
        for candidate in private_paths:
            try:
                status = candidate.stat()
            except FileNotFoundError:
                continue
            if status.st_uid != os.getuid() or status.st_mode & 0o077:
                raise Failure("E_STORAGE", "Data directories and files must be private")
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description="Checklist LLM MCP (stdio)")
    parser.add_argument(
        "--project-id",
        type=project_uuid,
        default=os.environ.get("CHECKLIST_PROJECT_ID"),
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=os.environ.get("CHECKLIST_DATA_DIR")
        or user_data_path("checklist-llm-mcp"),
    )
    commands = parser.add_subparsers(dest="command")
    export = commands.add_parser("export")
    export.add_argument("--checklist-id", required=True, type=project_uuid)
    export.add_argument(
        "--format", choices=["json", "markdown", "jsonl"], required=True
    )
    export.add_argument("--output", required=True, type=Path)
    load = commands.add_parser("import")
    load.add_argument("--input", required=True, type=Path)
    load.add_argument("--request-id", required=True, type=project_uuid)
    load.add_argument(
        "--expect-revision", required=True, type=revision_number, metavar="N"
    )
    projection = commands.add_parser("project")
    projection.add_argument("--checklist-id", required=True, type=project_uuid)
    commands.add_parser("doctor")
    serve = commands.add_parser("serve")
    serve.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--allow-remote", action="store_true")
    serve.add_argument("--allowed-host", action="append", default=[])
    serve.add_argument("--allowed-origin", action="append", default=[])
    args = parser.parse_args()
    if args.project_id is None:
        parser.error("--project-id or CHECKLIST_PROJECT_ID is required")
    if os.name != "nt":
        os.umask(0o077)
    try:
        if args.command == "doctor":
            result = diagnose(
                database_path(args.data_dir, args.project_id, create=False),
                args.project_id,
            )
            print(json.dumps(result, sort_keys=True))
            if (
                result["storage"] != "ok"
                or result["projection_stale"]
                or not result["write_permissions"]
            ):
                raise SystemExit(1)
            return
        store = Store(database_path(args.data_dir, args.project_id), args.project_id)
        if args.command == "serve" and args.transport == "http":
            from .http import serve_http

            if not 1 <= args.port <= 65535:
                parser.error("--port must be between 1 and 65535")
            serve_http(
                store,
                os.environ.get("CHECKLIST_LLM_MCP_HTTP_TOKEN", ""),
                args.host,
                args.port,
                args.allowed_host,
                args.allowed_origin,
                args.allow_remote,
            )
            return
        if args.command == "project":
            print(publish(store, args.checklist_id))
            return
        if args.command == "export":
            result = store.call(
                "checklist_export",
                {
                    "checklist_id": args.checklist_id,
                    "format": args.format,
                },
                limit=FILE_LIMIT,
            )
            content = result.pop("content").encode("utf-8")
            output = args.output
            with NamedTemporaryFile(dir=output.parent, delete=False) as handle:
                temporary = Path(handle.name)
            try:
                with temporary.open("wb") as stream:
                    stream.write(content)
                    stream.flush()
                    os.fsync(stream.fileno())
                # Publish without overwriting existing files, including SQLite files.
                os.link(temporary, output)
            finally:
                temporary.unlink()
            print(json.dumps(result, sort_keys=True))
            return
        if args.command == "import":
            with args.input.open("rb") as stream:
                content = stream.read(FILE_LIMIT + 1)
            if len(content) > FILE_LIMIT:
                raise Failure("E_LIMIT", "Snapshot exceeds 16 MiB")
            result = store.call(
                "checklist_llm",
                {
                    "action": "import",
                    "payload": content.decode("utf-8"),
                    "request_id": args.request_id,
                    "expect_revision": args.expect_revision,
                },
                limit=FILE_LIMIT,
            )
            print(json.dumps(result, sort_keys=True))
            return
    except Failure as exc:
        parser.error(f"{exc.payload['code']}: {exc}")
    except (OSError, sqlite3.Error):
        parser.error("E_STORAGE: database or file operation failed")
    except UnicodeError:
        parser.error("E_INPUT: snapshot is not valid UTF-8")
    create_server(store).run(transport="stdio", show_banner=False)


if __name__ == "__main__":
    main()
