import os
from pathlib import Path
from tempfile import TemporaryDirectory

from .core import FILE_LIMIT, Failure, Store, report, report_history


def matches(destination: Path, content: dict[str, bytes]) -> bool:
    if destination.is_symlink() or destination.is_junction():
        return False
    for name, data in content.items():
        path = destination / name
        if path.is_symlink() or not path.is_file() or path.stat().st_size != len(data):
            return False
        if path.read_bytes() != data:
            return False
    return True


def publish(store: Store, checklist_id: str) -> Path:
    with store.transaction(write=False) as db:
        snapshot = store.snapshot(db, checklist_id)
        document = store.export(db, snapshot, "json", FILE_LIMIT)
        history = report_history(db, checklist_id)
    content = {
        "report.md": report(snapshot, history).encode("utf-8"),
        "state.json": document["content"].encode("utf-8"),
    }
    parent = store.path.parent
    for component in ("checklists", checklist_id):
        parent = parent / component
        if parent.is_symlink() or parent.is_junction():
            raise Failure("E_STORAGE", "Unsafe projection path")
        parent.mkdir(mode=0o700, exist_ok=True)
    destination = parent / str(document["revision"])
    # A directory rename can replace an empty destination on POSIX.
    if destination.exists() or destination.is_symlink() or destination.is_junction():
        if matches(destination, content):
            return destination
        raise FileExistsError("Projection revision exists with different content")

    with TemporaryDirectory(dir=parent) as temporary:
        staging = Path(temporary) / "projection"
        staging.mkdir(mode=0o700)
        for name, data in content.items():
            with (staging / name).open("wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
        try:
            staging.rename(destination)
        except OSError:
            if not matches(destination, content):
                raise
    return destination
