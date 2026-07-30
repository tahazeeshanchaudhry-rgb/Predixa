"""
db.py  —  SQLite persistence layer

Replaces the in-memory jobs dict and adds:
  - users table  (authentication)
  - jobs  table  (survives server restarts)
  - api_keys table (optional per-client keys)

Uses only the Python standard library (sqlite3).
No ORM — keeps it simple and dependency-free.
"""

import sqlite3
import os
import json
import logging
from datetime import datetime

log = logging.getLogger(__name__)

DB_PATH = os.getenv("DB_PATH", "sbr.db")


# ==========================
# CONNECTION HELPER
# ==========================

def _conn():
    """Returns a sqlite3 connection with row_factory set."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row       # lets you access cols by name
    conn.execute("PRAGMA journal_mode=WAL")  # safe for concurrent writes
    return conn


# ==========================
# INIT — create tables
# ==========================

def init_db():
    """
    Called once on startup.
    Creates tables if they don't exist.
    """
    with _conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                username     TEXT    NOT NULL UNIQUE,
                email        TEXT    NOT NULL UNIQUE,
                password_hash TEXT   NOT NULL,
                plan         TEXT    NOT NULL DEFAULT 'free',
                created_at   TEXT    NOT NULL
            );

            CREATE TABLE IF NOT EXISTS jobs (
                id           TEXT    PRIMARY KEY,
                client       TEXT,
                user_id      INTEGER,
                status       TEXT    NOT NULL DEFAULT 'queued',
                created_at   TEXT    NOT NULL,
                completed_at TEXT,
                result_json  TEXT,
                error        TEXT,
                FOREIGN KEY (user_id) REFERENCES users(id)
            );

            CREATE INDEX IF NOT EXISTS idx_jobs_user ON jobs(user_id);
            CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
        """)
    log.info(f"Database initialised at {DB_PATH}")


# ==========================
# USER CRUD
# ==========================

def create_user(username: str, email: str, password_hash: str, plan: str = "free") -> int:
    """
    Inserts a new user. Returns the new user's id.
    Raises sqlite3.IntegrityError if username/email already exists.
    """
    now = datetime.utcnow().isoformat()
    with _conn() as conn:
        cur = conn.execute(
            "INSERT INTO users (username, email, password_hash, plan, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (username, email, password_hash, plan, now)
        )
        return cur.lastrowid


def get_user_by_username(username: str):
    with _conn() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()
    return dict(row) if row else None


def get_user_by_email(email: str):
    with _conn() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE email = ?", (email,)
        ).fetchone()
    return dict(row) if row else None


def get_user_by_id(user_id: int):
    with _conn() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE id = ?", (user_id,)
        ).fetchone()
    return dict(row) if row else None


# ==========================
# JOB CRUD
# ==========================

def create_job(job_id: str, client: str, user_id: int):
    """Insert a new job with status='queued'."""
    now = datetime.utcnow().isoformat()
    with _conn() as conn:
        conn.execute(
            "INSERT INTO jobs (id, client, user_id, status, created_at) VALUES (?, ?, ?, 'queued', ?)",
            (job_id, client, user_id, now)
        )


def update_job_status(job_id: str, status: str):
    """Set status to 'running' or 'failed'."""
    with _conn() as conn:
        conn.execute("UPDATE jobs SET status = ? WHERE id = ?", (status, job_id))


def complete_job(job_id: str, result: dict):
    """Mark job done and store full result as JSON."""
    now = datetime.utcnow().isoformat()
    with _conn() as conn:
        conn.execute(
            "UPDATE jobs SET status='done', completed_at=?, result_json=? WHERE id=?",
            (now, json.dumps(result), job_id)
        )


def fail_job(job_id: str, error: str):
    """Mark job failed and store error message."""
    now = datetime.utcnow().isoformat()
    with _conn() as conn:
        conn.execute(
            "UPDATE jobs SET status='failed', completed_at=?, error=? WHERE id=?",
            (now, error, job_id)
        )


def get_job(job_id: str):
    with _conn() as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    if not row:
        return None
    job = dict(row)
    if job.get("result_json"):
        job["result"] = json.loads(job.pop("result_json"))
    else:
        job.pop("result_json", None)
    return job


def get_jobs_for_user(user_id: int) -> list[dict]:
    with _conn() as conn:
        rows = conn.execute(
            "SELECT id, client, status, created_at, completed_at FROM jobs "
            "WHERE user_id = ? ORDER BY created_at DESC LIMIT 50",
            (user_id,)
        ).fetchall()
    return [dict(r) for r in rows]


def user_owns_client(user_id: int, client_name: str) -> bool:
    """True if this user has at least one job recorded under client_name.
    Used to authorize /reports/{client_name} without trusting the caller."""
    with _conn() as conn:
        row = conn.execute(
            "SELECT 1 FROM jobs WHERE user_id = ? AND client = ? LIMIT 1",
            (user_id, client_name)
        ).fetchone()
    return row is not None


# ==========================
# PLAN LIMITS
# ==========================

PLAN_LIMITS = {
    "free":       2,
    "starter":   10,
    "growth":    30,
    "pro":     9999,
}

def get_product_limit(plan: str) -> int:
    return PLAN_LIMITS.get(plan, 2)
