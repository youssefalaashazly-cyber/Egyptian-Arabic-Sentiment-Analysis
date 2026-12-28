"""SQLite database for user accounts (standard library only).

The database file is ./data/app.db (override with the DB_PATH env var).
Tables:
  users                  one row per account
  sessions               login tokens (only the SHA-256 hash is stored)
  password_reset_tokens  one-time reset links (only the SHA-256 hash is stored)
  analyses               each user's recent analyses (the "Recent" page)
Extra columns on users: avatar (small data: URL), save_history (0/1).
"""

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
SESSION_DAYS = 7
SESSION_DAYS_REMEMBER = 30
RESET_MINUTES = 30

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL COLLATE NOCASE UNIQUE,
    email         TEXT NOT NULL COLLATE NOCASE UNIQUE,
    password_hash TEXT NOT NULL,
    created_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS password_reset_tokens (
    token_hash TEXT PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL,
    used       INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS analyses (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    text       TEXT NOT NULL,
    label      TEXT NOT NULL,
    scores     TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
CREATE INDEX IF NOT EXISTS idx_analyses_user ON analyses(user_id, id DESC);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_reset_user ON password_reset_tokens(user_id);
"""


def db_path() -> Path:
    return Path(os.getenv("DB_PATH", ROOT_DIR / "data" / "app.db"))


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


@contextmanager
def connect():
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)
        # Older databases don't have the profile columns yet: add them in place.
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(users)")}
        if "avatar" not in cols:
            conn.execute("ALTER TABLE users ADD COLUMN avatar TEXT")
        if "save_history" not in cols:
            conn.execute("ALTER TABLE users ADD COLUMN save_history INTEGER NOT NULL DEFAULT 1")


# ---------- passwords (scrypt + random salt) ----------
def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt_hex, digest_hex = stored.split("$")
        digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt_hex), n=2**14, r=8, p=1)
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


# ---------- users ----------
def create_user(username: str, email: str, password: str) -> int:
    """Raises ValueError("username") or ValueError("email") if already taken."""
    with connect() as conn:
        for field, value in (("username", username), ("email", email)):
            if conn.execute(f"SELECT 1 FROM users WHERE {field} = ?", (value,)).fetchone():
                raise ValueError(field)
        cur = conn.execute(
            "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
            (username, email, hash_password(password)),
        )
        return cur.lastrowid


def find_user(identity: str):
    """Look a user up by email or username."""
    with connect() as conn:
        return conn.execute(
            "SELECT * FROM users WHERE email = ? OR username = ?", (identity, identity)
        ).fetchone()


def set_password(user_id: int, password: str) -> None:
    with connect() as conn:
        conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(password), user_id))
        conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))  # log out everywhere


def user_by_id(user_id: int):
    with connect() as conn:
        return conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def set_username(user_id: int, username: str) -> None:
    """Raises ValueError("username") if another account already has it."""
    with connect() as conn:
        if conn.execute(
            "SELECT 1 FROM users WHERE username = ? AND id != ?", (username, user_id)
        ).fetchone():
            raise ValueError("username")
        conn.execute("UPDATE users SET username = ? WHERE id = ?", (username, user_id))


def set_avatar(user_id: int, avatar: str | None) -> None:
    with connect() as conn:
        conn.execute("UPDATE users SET avatar = ? WHERE id = ?", (avatar, user_id))


def set_save_history(user_id: int, value: bool) -> None:
    with connect() as conn:
        conn.execute("UPDATE users SET save_history = ? WHERE id = ?", (1 if value else 0, user_id))


def delete_user(user_id: int) -> None:
    with connect() as conn:  # sessions, reset tokens and analyses go with it (ON DELETE CASCADE)
        conn.execute("DELETE FROM users WHERE id = ?", (user_id,))


def delete_all_sessions(user_id: int) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))


# ---------- analyses (history) ----------
HISTORY_KEEP = 200  # per user: older ones are dropped


def add_analysis(user_id: int, text: str, label: str, scores: dict) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO analyses (user_id, text, label, scores) VALUES (?, ?, ?, ?)",
            (user_id, text, label, json.dumps(scores)),
        )
        conn.execute(
            "DELETE FROM analyses WHERE user_id = ? AND id NOT IN "
            "(SELECT id FROM analyses WHERE user_id = ? ORDER BY id DESC LIMIT ?)",
            (user_id, user_id, HISTORY_KEEP),
        )


def list_analyses(user_id: int, limit: int = 50, offset: int = 0, label: str | None = None):
    """Newest first. Pass label ("Positive", "Neutral", "Negative") to see only that kind."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT id, text, label, scores, created_at FROM analyses "
            "WHERE user_id = ? AND (? IS NULL OR label = ?) ORDER BY id DESC LIMIT ? OFFSET ?",
            (user_id, label, label, limit, offset),
        ).fetchall()
    return [{**dict(r), "scores": json.loads(r["scores"])} for r in rows]


def analysis_stats(user_id: int) -> dict:
    with connect() as conn:
        rows = conn.execute(
            "SELECT label, COUNT(*) AS n FROM analyses WHERE user_id = ? GROUP BY label", (user_id,)
        ).fetchall()
    stats = {r["label"]: r["n"] for r in rows}
    stats["total"] = sum(stats.values())
    return stats


def delete_analysis(user_id: int, analysis_id: int) -> bool:
    with connect() as conn:
        cur = conn.execute("DELETE FROM analyses WHERE id = ? AND user_id = ?", (analysis_id, user_id))
        return cur.rowcount > 0


def clear_analyses(user_id: int) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM analyses WHERE user_id = ?", (user_id,))


# ---------- sessions ----------
def create_session(user_id: int, remember: bool = False) -> str:
    token = secrets.token_urlsafe(32)
    days = SESSION_DAYS_REMEMBER if remember else SESSION_DAYS
    with connect() as conn:
        conn.execute("DELETE FROM sessions WHERE expires_at < ?", (_iso(_now()),))
        conn.execute(
            "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
            (_hash_token(token), user_id, _iso(_now() + timedelta(days=days))),
        )
    return token


def user_for_session(token: str):
    with connect() as conn:
        return conn.execute(
            "SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id "
            "WHERE s.token_hash = ? AND s.expires_at > ?",
            (_hash_token(token), _iso(_now())),
        ).fetchone()


def delete_session(token: str) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (_hash_token(token),))


# ---------- password reset ----------
def create_reset_token(user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    with connect() as conn:
        conn.execute("DELETE FROM password_reset_tokens WHERE user_id = ?", (user_id,))
        conn.execute(
            "INSERT INTO password_reset_tokens (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
            (_hash_token(token), user_id, _iso(_now() + timedelta(minutes=RESET_MINUTES))),
        )
    return token


def consume_reset_token(token: str):
    """Returns the user_id and marks the token used, or None if invalid/expired/used."""
    with connect() as conn:
        row = conn.execute(
            "SELECT user_id FROM password_reset_tokens "
            "WHERE token_hash = ? AND used = 0 AND expires_at > ?",
            (_hash_token(token), _iso(_now())),
        ).fetchone()
        if not row:
            return None
        conn.execute("UPDATE password_reset_tokens SET used = 1 WHERE token_hash = ?", (_hash_token(token),))
        return row["user_id"]
