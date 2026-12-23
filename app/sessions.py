"""Short-lived browser sessions for the local demo."""

import hashlib
import secrets
import sqlite3
import time

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from .access import PEOPLE


LIFETIME = 30 * 60
COOKIE = "grantdesk_session"
hasher = PasswordHasher()


def new_passwords() -> dict[str, str]:
    return {user: secrets.token_urlsafe(10) for user in PEOPLE}


def matches(stored_hash: str, password: str) -> bool:
    try:
        return hasher.verify(stored_hash, password)
    except VerifyMismatchError:
        return False


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start(db: sqlite3.Connection, username: str, previous: str | None) -> str:
    now = int(time.time())
    token = secrets.token_urlsafe(32)
    with db:
        db.execute("DELETE FROM sessions WHERE expires <= ?", (now,))
        if previous:
            db.execute("DELETE FROM sessions WHERE digest = ?", (digest(previous),))
        db.execute("INSERT INTO sessions VALUES (?, ?, ?)",
                   (digest(token), username, now + LIFETIME))
    return token


def current_user(db: sqlite3.Connection, token: str | None) -> str | None:
    if not token:
        return None
    row = db.execute("SELECT username FROM sessions WHERE digest = ? AND expires > ?",
                     (digest(token), int(time.time()))).fetchone()
    return row["username"] if row else None


def end(db: sqlite3.Connection, token: str | None) -> None:
    if token:
        with db:
            db.execute("DELETE FROM sessions WHERE digest = ?", (digest(token),))
