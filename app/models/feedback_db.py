import sqlite3
from contextlib import closing
import os
import json
import uuid
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
import psycopg
from psycopg.rows import dict_row
from app.config import settings

def _get_db_path() -> str:
    path = getattr(settings, "FEEDBACK_DB_PATH", "feedback.db")
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    return path


class ChatPostgresConnection(psycopg.Connection):
    """Use one set of fixed, parameterized chat queries with both DB-API drivers."""
    def execute(self, query, params=None, **options):
        return super().execute(query.replace("?", "%s"), params, **options)


def get_connection() -> sqlite3.Connection | ChatPostgresConnection:
    if settings.CHAT_DATABASE_URL:
        return ChatPostgresConnection.connect(settings.CHAT_DATABASE_URL, row_factory=dict_row, connect_timeout=5)
    conn = sqlite3.connect(_get_db_path(), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def lock_write(conn, resource):
    if isinstance(conn, ChatPostgresConnection):
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(?, 0))", (resource,))
    else:
        conn.execute("BEGIN IMMEDIATE")


def init_feedback_db():
    with closing(get_connection()) as conn, conn:
        lock_write(conn, "trustrag.chat.schema")
        conn.execute("""
        CREATE TABLE IF NOT EXISTS threads (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            title TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """)
        conn.execute("""
        CREATE TABLE IF NOT EXISTS thread_messages (
            id TEXT PRIMARY KEY,
            thread_id TEXT NOT NULL,
            user_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            sources TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY(thread_id) REFERENCES threads(id) ON DELETE CASCADE
        );
        """)
        conn.execute("""
        CREATE TABLE IF NOT EXISTS feedback (
            id TEXT PRIMARY KEY,
            message_id TEXT NOT NULL REFERENCES thread_messages(id) ON DELETE CASCADE,
            user_id TEXT NOT NULL,
            rating TEXT NOT NULL,
            comment TEXT,
            created_at TEXT NOT NULL
        );
        """)
        if isinstance(conn, ChatPostgresConnection):
            conn.execute("ALTER TABLE thread_messages ADD COLUMN IF NOT EXISTS turn_status TEXT")
            conn.execute("ALTER TABLE thread_messages ADD COLUMN IF NOT EXISTS reply_to TEXT")
        else:
            columns = {row["name"] for row in conn.execute("PRAGMA table_info(thread_messages)")}
            if "turn_status" not in columns:
                conn.execute("ALTER TABLE thread_messages ADD COLUMN turn_status TEXT")
            if "reply_to" not in columns:
                conn.execute("ALTER TABLE thread_messages ADD COLUMN reply_to TEXT")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_threads_user ON threads(user_id);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_messages_thread ON thread_messages(thread_id);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_messages_recent ON thread_messages(thread_id, user_id, created_at DESC);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_feedback_msg ON feedback(message_id);")
        conn.execute("""
        CREATE TABLE IF NOT EXISTS managed_documents (
            id TEXT PRIMARY KEY, owner TEXT NOT NULL, collection TEXT NOT NULL,
            name TEXT NOT NULL, size INTEGER NOT NULL, received INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL, status TEXT NOT NULL, chunks INTEGER NOT NULL DEFAULT 0,
            digest TEXT, UNIQUE(owner, collection, digest), UNIQUE(owner, collection, name)
        )
        """)
        conn.commit()


def upsert_thread(thread_id: str, user_id: str, title: Optional[str] = None) -> Dict[str, Any]:
    now = datetime.now(timezone.utc).isoformat()
    default_title = (title or "New Conversation")[:60]
    with closing(get_connection()) as conn, conn:
        lock_write(conn, thread_id)
        row = conn.execute("SELECT * FROM threads WHERE id = ?", (thread_id,)).fetchone()
        if row:
            if row["user_id"] != user_id:
                raise PermissionError("Access denied: thread owned by another user.")
            if title and title != row["title"]:
                conn.execute("UPDATE threads SET title = ?, updated_at = ? WHERE id = ?", (title, now, thread_id))
            else:
                conn.execute("UPDATE threads SET updated_at = ? WHERE id = ?", (now, thread_id))
            conn.commit()
            return {"id": thread_id, "user_id": user_id, "title": title or row["title"], "updated_at": now}
        else:
            conn.execute(
                "INSERT INTO threads (id, user_id, title, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                (thread_id, user_id, default_title, now, now)
            )
            conn.commit()
            return {"id": thread_id, "user_id": user_id, "title": default_title, "created_at": now, "updated_at": now}


def add_thread_message(thread_id: str, user_id: str, role: str, content: str, sources: Optional[List[dict]] = None,
                       *, pending: bool = False, reply_to: Optional[str] = None) -> str:
    msg_id = f"msg-{uuid.uuid4().hex[:12]}"
    now = datetime.now(timezone.utc).isoformat()
    sources_json = json.dumps(sources) if sources else None

    with closing(get_connection()) as conn, conn:
        lock_write(conn, thread_id)
        row = conn.execute("SELECT user_id, title FROM threads WHERE id = ?", (thread_id,)).fetchone()
        if not row:
            # Create thread on first message
            title = content[:40].replace("\n", " ").strip() or "New Conversation"
            conn.execute(
                "INSERT INTO threads (id, user_id, title, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                (thread_id, user_id, title, now, now)
            )
        elif row["user_id"] != user_id:
            raise PermissionError("Access denied: thread owned by another user.")
        else:
            conn.execute("UPDATE threads SET updated_at = ? WHERE id = ?", (now, thread_id))

        conn.execute(
            "INSERT INTO thread_messages (id, thread_id, user_id, role, content, sources, created_at, turn_status, reply_to) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (msg_id, thread_id, user_id, role, content, sources_json, now, "pending" if pending else None, reply_to)
        )
        if reply_to:
            updated = conn.execute(
                "UPDATE thread_messages SET turn_status='completed' WHERE id=? AND thread_id=? AND user_id=? AND role='user' AND turn_status='pending'",
                (reply_to, thread_id, user_id),
            )
            if updated.rowcount != 1:
                raise ValueError("Cannot complete a turn which is no longer pending.")
        conn.commit()
    return msg_id


def fail_pending_turn(message_id: str, user_id: str):
    with closing(get_connection()) as conn, conn:
        conn.execute("UPDATE thread_messages SET turn_status='failed' WHERE id=? AND user_id=? AND turn_status='pending'",
                     (message_id, user_id))


def get_user_threads(user_id: str) -> List[Dict[str, Any]]:
    with closing(get_connection()) as conn, conn:
        rows = conn.execute(
            "SELECT id, title, created_at, updated_at FROM threads WHERE user_id = ? ORDER BY updated_at DESC",
            (user_id,)
        ).fetchall()
        return [dict(r) for r in rows]


def recent_messages(thread_id: str, user_id: str) -> list[dict]:
    """Fetch only the turns and text the responder can use."""
    with closing(get_connection()) as conn, conn:
        rows = conn.execute(
            """SELECT role, substr(content, 1, 1000) AS content FROM thread_messages
               WHERE thread_id = ? AND user_id = ?
               AND (turn_status IS NULL OR turn_status='completed')
               ORDER BY created_at DESC, id DESC LIMIT 6""",
            (thread_id, user_id),
        ).fetchall()
    return [dict(row) for row in reversed(rows)]


def get_thread_detail(thread_id: str, user_id: str) -> Optional[Dict[str, Any]]:
    with closing(get_connection()) as conn, conn:
        thread = conn.execute("SELECT id, user_id, title, created_at, updated_at FROM threads WHERE id = ?", (thread_id,)).fetchone()
        if not thread:
            return None
        if thread["user_id"] != user_id:
            raise PermissionError("Access denied: thread owned by another user.")

        msgs = conn.execute(
            "SELECT id, role, content, sources, created_at, turn_status, reply_to FROM thread_messages WHERE thread_id = ? AND user_id = ? ORDER BY created_at ASC, id ASC",
            (thread_id, user_id)
        ).fetchall()

        parsed_msgs = []
        for m in msgs:
            d = dict(m)
            d["sources"] = json.loads(d["sources"]) if d.get("sources") else None
            parsed_msgs.append(d)

        return {
            "id": thread["id"],
            "title": thread["title"],
            "created_at": thread["created_at"],
            "updated_at": thread["updated_at"],
            "messages": parsed_msgs
        }


def delete_user_thread(thread_id: str, user_id: str) -> bool:
    with closing(get_connection()) as conn, conn:
        lock_write(conn, thread_id)
        thread = conn.execute("SELECT user_id FROM threads WHERE id = ?", (thread_id,)).fetchone()
        if not thread:
            return False
        if thread["user_id"] != user_id:
            raise PermissionError("Access denied: thread owned by another user.")

        conn.execute("DELETE FROM feedback WHERE message_id IN (SELECT id FROM thread_messages WHERE thread_id = ?)", (thread_id,))
        conn.execute("DELETE FROM thread_messages WHERE thread_id = ?", (thread_id,))
        conn.execute("DELETE FROM threads WHERE id = ?", (thread_id,))
        conn.commit()
        return True


def save_feedback(message_id: str, user_id: str, rating: str, comment: Optional[str] = None) -> str:
    fb_id = f"fb-{uuid.uuid4().hex[:12]}"
    now = datetime.now(timezone.utc).isoformat()
    with closing(get_connection()) as conn, conn:
        inserted = conn.execute(
            """INSERT INTO feedback (id, message_id, user_id, rating, comment, created_at)
               SELECT ?, id, user_id, ?, ?, ? FROM thread_messages
               WHERE id = ? AND user_id = ? AND role = 'assistant'""",
            (fb_id, rating, comment, now, message_id, user_id),
        )
        if not inserted.rowcount:
            raise LookupError("Assistant message unavailable.")
        conn.commit()
    return fb_id
