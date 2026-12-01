import argparse
import os
import sqlite3
import sys
from pathlib import Path
from uuid import UUID

from platformdirs import user_data_path

from .core import Failure, Store
from .server import create_server


def project_uuid(value: str) -> str:
    try:
        if str(UUID(value)) == value:
            return value
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("expected a lowercase canonical UUID")


def database_path(root: Path, project_id: str) -> Path:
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
    args = parser.parse_args()
    if args.project_id is None:
        parser.error("--project-id or CHECKLIST_PROJECT_ID is required")
    if os.name != "nt":
        os.umask(0o077)
    try:
        store = Store(database_path(args.data_dir, args.project_id), args.project_id)
    except Failure as exc:
        parser.error(f"{exc.payload['code']}: {exc}")
    except (OSError, sqlite3.Error):
        parser.error("E_STORAGE: unable to open project database")
    create_server(store).run(transport="stdio", show_banner=False)


if __name__ == "__main__":
    main()
