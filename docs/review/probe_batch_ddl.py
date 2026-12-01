"""Проверка опубликованной схемы и транзакционного протокола batch."""

import hashlib
import json
import re
import sqlite3
import sys
from pathlib import Path


def main():
    model = Path(__file__).resolve().parents[1] / "DATA_MODEL.md"
    sql = re.search(r"```sql\n(.*?)```", model.read_text(encoding="utf-8"), re.S)[1]
    workflow = "00000000-0000-4000-8000-000000000001"
    project = "00000000-0000-4000-8000-000000000002"
    now = "2026-12-01T00:00:00Z"
    db = sqlite3.connect(":memory:")
    db.executescript(sql)
    print(f"Python {sys.version.split()[0]}, SQLite {sqlite3.sqlite_version}: DDL OK")
    with db:
        db.execute(
            "INSERT INTO checklist VALUES (?, 'goal', 'active', 1, 2, ?, ?, ?, "
            "NULL, NULL, NULL, NULL, NULL)", (workflow, now, now, now)
        )
        db.execute("INSERT INTO project_state VALUES (1, ?, 1, ?)", (project, workflow))
        db.execute("INSERT INTO event VALUES (?, 1, 'init', ?, '{}', 'fixture')", (workflow, now))
        db.execute(
            "INSERT INTO task (checklist_id,id,position,title,description,status,priority,"
            "required,acceptance_json,depends_json,created_at,updated_at) VALUES "
            "(?,'T-001',1,'initial','','pending','medium',1,'[\"ok\"]','[]',?,?)",
            (workflow, now, now),
        )
    print("workflow, initial task and open pointer OK")

    def batch(key, expected, titles, positions):
        body = json.dumps([expected, titles, positions], separators=(",", ":"))
        digest = hashlib.sha256(body.encode()).hexdigest()
        db.execute("BEGIN IMMEDIATE")
        with db:
            previous = db.execute(
                "SELECT request_hash,response_json FROM receipt WHERE scope=? "
                "AND tool='checklist_add' AND request_id=?", (workflow, key)
            ).fetchone()
            if previous:
                if previous[0] != digest:
                    raise ValueError("E_IDEMPOTENCY")
                return json.loads(previous[1])
            revision, seq = db.execute(
                "SELECT revision,next_task_seq FROM checklist WHERE id=?", (workflow,)
            ).fetchone()
            if expected != revision:
                raise ValueError("E_CONFLICT")
            added = []
            for offset, (title, position) in enumerate(zip(titles, positions, strict=True)):
                task_id = f"T-{seq + offset:03d}"
                db.execute(
                    "INSERT INTO task (checklist_id,id,position,title,description,status,priority,"
                    "required,acceptance_json,depends_json,created_at,updated_at) VALUES "
                    "(?,?,?,?,'','pending','medium',1,'[\"ok\"]','[]',?,?)",
                    (workflow, task_id, position, title, now, now),
                )
                added.append(task_id)
            db.execute("UPDATE checklist SET revision=?,next_task_seq=? WHERE id=?",
                       (revision + 1, seq + len(added), workflow))
            db.execute("INSERT INTO event VALUES (?,?,'add',?,'[]','fixture')",
                       (workflow, revision + 1, now))
            result = {"revision": revision + 1, "added": added}
            db.execute("INSERT INTO receipt VALUES (?,'checklist_add',?,?,?)",
                       (workflow, key, digest, json.dumps(result)))
            return result

    def unchanged_on_failure(action, error_type, message):
        before = list(db.iterdump())
        try:
            action()
        except error_type as exc:
            actual = getattr(exc, "sqlite_errorname", str(exc))
            assert actual == message, actual
        else:
            raise AssertionError(f"expected {message}")
        assert not db.in_transaction and list(db.iterdump()) == before
        print(f"{message}: rollback, unchanged database")

    first = ("00000000-0000-4000-8000-000000000003", 1, ["first", "second"], [2, 3])
    assert batch(*first) == {"revision": 2, "added": ["T-002", "T-003"]}
    before = list(db.iterdump())
    assert batch(*first) == {"revision": 2, "added": ["T-002", "T-003"]}
    assert list(db.iterdump()) == before
    print("two-task batch and exact replay at stale revision OK")
    unchanged_on_failure(lambda: batch(first[0], 1, ["other"], [4]), ValueError, "E_IDEMPOTENCY")
    second = "00000000-0000-4000-8000-000000000004"
    unchanged_on_failure(lambda: batch(second, 1, ["stale"], [4]), ValueError, "E_CONFLICT")
    unchanged_on_failure(lambda: batch(second, 2, ["third", "fourth"], [4, 3]),
                         sqlite3.IntegrityError, "SQLITE_CONSTRAINT_UNIQUE")
    assert batch(second, 2, ["third", "fourth"], [4, 5]) == {
        "revision": 3, "added": ["T-004", "T-005"]
    }

    def insert_duplicate_receipt():
        with db:
            db.execute("INSERT INTO receipt SELECT * FROM receipt LIMIT 1")

    unchanged_on_failure(insert_duplicate_receipt,
                         sqlite3.IntegrityError, "SQLITE_CONSTRAINT_PRIMARYKEY")
    assert db.execute("SELECT COUNT(*) FROM task").fetchone() == (5,)
    assert db.execute("SELECT COUNT(*) FROM receipt").fetchone() == (2,)
    assert db.execute("SELECT COUNT(*) FROM event").fetchone() == (3,)
    assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    print("retry after rollback OK; tasks=5 receipts=2 events=3; foreign_key_check=[]; integrity_check=ok")
    db.close()


if __name__ == "__main__":
    main()
