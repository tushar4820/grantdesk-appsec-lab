"""Access policy and request history. A request has at most one final event."""

from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
import sqlite3
import time
from typing import Literal


@dataclass(frozen=True)
class Person:
    name: str
    role: Literal["Employee", "Reviewer"]


PEOPLE = {
    "asha": Person("Asha Roy", "Employee"),
    "kabir": Person("Kabir Das", "Employee"),
    "mira": Person("Mira Shah", "Reviewer"),
    "dev": Person("Dev Rao", "Reviewer"),
}

RESOURCES = {
    "reports": "Analytics workspace",
    "billing": "Billing reports",
    "design": "Design library",
    "staging": "Staging environment",
    "support": "Support inbox",
}


class AlreadyDecided(Exception):
    """A competing review or cancellation has already completed."""


class DuplicateRequest(Exception):
    """An open request or a standing approval already covers this resource."""


def connect(path: Path) -> sqlite3.Connection:
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def initialize(path: Path, *, examples: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(connect(path)) as db, db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS sessions (
                digest TEXT PRIMARY KEY,
                username TEXT NOT NULL,
                expires INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS requests (
                id INTEGER PRIMARY KEY,
                owner TEXT NOT NULL,
                resource TEXT NOT NULL,
                reason TEXT NOT NULL,
                created INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS outcomes (
                request_id INTEGER PRIMARY KEY REFERENCES requests(id),
                status TEXT NOT NULL CHECK (status IN ('approved','declined','cancelled')),
                actor TEXT NOT NULL,
                note TEXT NOT NULL,
                recorded INTEGER NOT NULL
            );
        """)
        # Each launch creates new local credentials. Old sessions end with them.
        db.execute("DELETE FROM sessions")
        if examples and not db.execute("SELECT 1 FROM requests LIMIT 1").fetchone():
            seed_examples(db)


def seed_examples(db: sqlite3.Connection) -> None:
    now = int(time.time())
    db.executemany("INSERT INTO requests VALUES (?, ?, ?, ?, ?)", [
        (101, "asha", "reports", "Compare weekly sign-up trends for the product review.", now - 98100),
        (102, "kabir", "design", "Check the latest components for the account settings page.", now - 88100),
        (103, "mira", "staging", "Verify the approval screen before the release.", now - 5400),
        (104, "kabir", "billing", "Reconcile the monthly vendor invoices.", now - 3100),
        (105, "asha", "support", "Cover the support rotation while the team is away.", now - 1200),
    ])
    db.executemany("INSERT INTO outcomes VALUES (?, ?, ?, ?, ?)", [
        (101, "approved", "dev", "Read-only reporting fits this review.", now - 92900),
        (102, "declined", "mira", "Please use the public component catalogue.", now - 81900),
    ])


def submit(db: sqlite3.Connection, owner: str, resource: str, reason: str) -> int:
    # Serialize the eligibility check and insert, including double clicks in two tabs.
    with db:
        db.execute("BEGIN IMMEDIATE")
        existing = db.execute("""
            SELECT COALESCE(o.status, 'pending') AS status
            FROM requests r LEFT JOIN outcomes o ON o.request_id = r.id
            WHERE r.owner = ? AND r.resource = ?
              AND (o.request_id IS NULL OR o.status = 'approved')
        """, (owner, resource)).fetchone()
        if existing:
            raise DuplicateRequest(existing["status"])
        row = db.execute("""
            INSERT INTO requests (owner, resource, reason, created)
            VALUES (?, ?, ?, ?)
        """, (owner, resource, reason, int(time.time())))
        return row.lastrowid


def can_review(username: str, owner: str) -> bool:
    return PEOPLE[username].role == "Reviewer" and username != owner


def finish(db: sqlite3.Connection, username: str, request_id: int, status: str, note: str) -> None:
    with db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT owner FROM requests WHERE id = ?", (request_id,)).fetchone()
        if row is None:
            raise LookupError
        if status == "cancelled":
            if username != row["owner"]:
                raise PermissionError
        elif not can_review(username, row["owner"]):
            raise PermissionError

        # The primary key makes the first decision final. Never replace it on retry.
        inserted = db.execute("""
            INSERT INTO outcomes (request_id, status, actor, note, recorded)
            VALUES (?, ?, ?, ?, ?) ON CONFLICT(request_id) DO NOTHING
        """, (request_id, status, username, note, int(time.time())))
        if inserted.rowcount == 0:
            raise AlreadyDecided


def visible_requests(db: sqlite3.Connection, username: str) -> list[dict]:
    reviewer = PEOPLE[username].role == "Reviewer"
    rows = db.execute("""
        SELECT r.*, COALESCE(o.status, 'pending') AS status, o.actor, o.recorded, o.note
        FROM requests r LEFT JOIN outcomes o ON r.id = o.request_id
        WHERE r.owner = ? OR ?
        ORDER BY r.id DESC
    """, (username, reviewer))
    result = []
    for row in rows:
        item = dict(row)
        item["requester"] = PEOPLE[row["owner"]].name
        item["decided_by"] = PEOPLE[row["actor"]].name if row["actor"] else None
        pending = row["status"] == "pending"
        item["can_review"] = pending and can_review(username, row["owner"])
        item["can_cancel"] = pending and username == row["owner"]
        result.append(item)
    return result
