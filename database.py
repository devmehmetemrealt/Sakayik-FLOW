import sqlite3
import json
from datetime import datetime, timezone
from config import DB_PATH, MAX_WORKFLOWS_PER_USER

def now():
    return datetime.now(timezone.utc).isoformat()

def get_connection():
    db = sqlite3.connect(str(DB_PATH), timeout=30)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA busy_timeout=30000")
    return db

def init_db():
    with get_connection() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users(
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS workflows(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            definition TEXT NOT NULL,
            enabled INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(user_id)
            ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS workflow_runs(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            workflow_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            status TEXT NOT NULL,
            details TEXT,
            started_at TEXT NOT NULL,
            finished_at TEXT,
            FOREIGN KEY(workflow_id) REFERENCES workflows(id)
            ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_workflows_user
        ON workflows(user_id);
        """)
        
def upsert_user(user_id, username=None, first_name=None):
    with get_connection() as db:
        db.execute("""
        INSERT INTO users VALUES(?,?,?,?)
        ON CONFLICT(user_id) DO UPDATE SET
        username=excluded.username,
        first_name=excluded.first_name
        """, (user_id, username, first_name, now()))

def create_workflow(user_id, name, definition):
    with get_connection() as db:
        count = db.execute(
            "SELECT COUNT(*) FROM workflows WHERE user_id=?",
            (user_id,)
        ).fetchone()[0]

        if count >= MAX_WORKFLOWS_PER_USER:
            raise ValueError("Otomasyon sınırına ulaştın.")

        timestamp = now()
        cursor = db.execute("""
        INSERT INTO workflows
        (user_id,name,definition,enabled,created_at,updated_at)
        VALUES(?,?,?,1,?,?)
        """, (
            user_id, name,
            json.dumps(definition, ensure_ascii=False),
            timestamp, timestamp
        ))
        return cursor.lastrowid

def get_workflow(workflow_id):
    with get_connection() as db:
        row = db.execute(
            "SELECT * FROM workflows WHERE id=?",
            (workflow_id,)
        ).fetchone()
        return dict(row) if row else None

def get_user_workflow(workflow_id, user_id):
    with get_connection() as db:
        row = db.execute("""
        SELECT * FROM workflows
        WHERE id=? AND user_id=?
        """, (workflow_id, user_id)).fetchone()
        return dict(row) if row else None

def get_user_workflows(user_id):
    with get_connection() as db:
        rows = db.execute("""
        SELECT * FROM workflows
        WHERE user_id=? ORDER BY id DESC
        """, (user_id,)).fetchall()
        return [dict(row) for row in rows]

def get_all_workflows():
    with get_connection() as db:
        return [
            dict(row) for row in db.execute(
                "SELECT * FROM workflows ORDER BY id DESC"
            ).fetchall()
        ]

def set_workflow_enabled(workflow_id, user_id, enabled):
    with get_connection() as db:
        result = db.execute("""
        UPDATE workflows SET enabled=?, updated_at=?
        WHERE id=? AND user_id=?
        """, (int(enabled), now(), workflow_id, user_id))
        return result.rowcount > 0

def delete_workflow(workflow_id, user_id):
    with get_connection() as db:
        result = db.execute("""
        DELETE FROM workflows WHERE id=? AND user_id=?
        """, (workflow_id, user_id))
        return result.rowcount > 0

def create_run(workflow_id, user_id):
    with get_connection() as db:
        cursor = db.execute("""
        INSERT INTO workflow_runs
        (workflow_id,user_id,status,details,started_at)
        VALUES(?,?,'running','',?)
        """, (workflow_id, user_id, now()))
        return cursor.lastrowid

def finish_run(run_id, status, details=""):
    with get_connection() as db:
        db.execute("""
        UPDATE workflow_runs
        SET status=?, details=?, finished_at=?
        WHERE id=?
        """, (status, details[:4000], now(), run_id))

def get_user_history(user_id, limit=10):
    with get_connection() as db:
        rows = db.execute("""
        SELECT workflow_runs.*, workflows.name AS workflow_name
        FROM workflow_runs
        LEFT JOIN workflows ON workflows.id=workflow_runs.workflow_id
        WHERE workflow_runs.user_id=?
        ORDER BY workflow_runs.id DESC LIMIT ?
        """, (user_id, limit)).fetchall()
        return [dict(row) for row in rows]

def get_statistics():
    with get_connection() as db:
        return {
            "users": db.execute("SELECT COUNT(*) FROM users").fetchone()[0],
            "workflows": db.execute("SELECT COUNT(*) FROM workflows").fetchone()[0],
            "active_workflows": db.execute(
                "SELECT COUNT(*) FROM workflows WHERE enabled=1"
            ).fetchone()[0],
            "runs": db.execute("SELECT COUNT(*) FROM workflow_runs").fetchone()[0]
        }
