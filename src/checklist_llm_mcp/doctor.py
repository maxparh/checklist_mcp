import os
import sqlite3
import sys
from contextlib import closing
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from uuid import UUID

from .core import FILE_LIMIT, Failure, Object, Store, report, report_history
from .projection import matches


def diagnose(path: Path, project_id: str) -> Object:
    components: dict[str, str | None] = {}
    for package in ("checklist-llm-mcp", "fastmcp", "mcp", "platformdirs"):
        try:
            components[package] = version(package)
        except PackageNotFoundError:
            components[package] = None
    result: Object = {
        "python": sys.version.split()[0],
        "application": components["checklist-llm-mcp"],
        "components": components,
        "database": str(path),
        "configuration": "ok",
        "storage": "missing",
        "readable": False,
        "write_permissions": False,
        "schema_version": None,
        "projection_stale": [],
    }
    if not path.is_file():
        return result
    result["write_permissions"] = os.access(path, os.W_OK) and os.access(
        path.parent, os.W_OK
    )
    try:
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")
            result["schema_version"] = db.execute("PRAGMA user_version").fetchone()[0]
            result["readable"] = True
            if result["schema_version"] != 1:
                result["storage"] = "unsupported_schema"
                return result
            if [r[0] for r in db.execute("PRAGMA integrity_check")] != [
                "ok"
            ] or db.execute("PRAGMA foreign_key_check").fetchone() is not None:
                result["storage"] = "integrity_error"
                return result
            project = Store.project(db)
            if project["project_id"] != project_id:
                result["storage"] = "project_mismatch"
                return result
            result["storage"] = "ok"
            for row in db.execute("SELECT id,status FROM checklist ORDER BY id"):
                checklist_id = row["id"]
                if str(UUID(checklist_id)) != checklist_id:
                    result["storage"] = "integrity_error"
                    break
                snapshot = Store.snapshot(db, checklist_id)
                revision = snapshot["checklist"]["revision"]
                root = path.parent / "checklists"
                directory = root / checklist_id
                destination = directory / str(revision)
                unsafe = any(
                    item.is_symlink() or item.is_junction()
                    for item in (root, directory, destination)
                )
                if (
                    row["status"] != "completed"
                    and not unsafe
                    and not destination.exists()
                ):
                    continue
                try:
                    content = {
                        "report.md": report(
                            snapshot, report_history(db, checklist_id)
                        ).encode("utf-8"),
                        "state.json": Store.export(db, snapshot, "json", FILE_LIMIT)[
                            "content"
                        ].encode("utf-8"),
                    }
                    current = not unsafe and matches(destination, content)
                except (OSError, Failure):
                    current = False
                if not current:
                    result["projection_stale"].append(
                        {"checklist_id": checklist_id, "revision": revision}
                    )
    except (sqlite3.Error, OSError, Failure, ValueError):
        result["storage"] = "unavailable_or_invalid"
    return result
