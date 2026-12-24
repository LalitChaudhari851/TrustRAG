"""Only a committed ready row grants access to an upload's unique vector namespace."""
from contextlib import closing
from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel

from app.config import settings
from app.models.feedback_db import get_connection, lock_write


class Document(BaseModel):
    id: str
    name: str
    size: int
    received: int
    created_at: str
    status: Literal["uploading", "indexing", "ready", "failed", "cleanup_required"]
    chunks: int
    suggestions: list[str] = []


def published(owner):
    with closing(get_connection()) as db:
        rows = db.execute(
            "SELECT id,name FROM managed_documents WHERE owner=? AND collection=? AND status='ready'",
            (owner, settings.QDRANT_COLLECTION),
        ).fetchall()
    return {"managed:" + row["id"]: row["name"] for row in rows}


def inventory(owner, document_id=None):
    sql = "SELECT * FROM managed_documents WHERE owner=? AND collection=?"
    args = [owner, settings.QDRANT_COLLECTION]
    if document_id is not None:
        sql += " AND id=?"
        args.append(document_id)
    with closing(get_connection()) as db:
        return [Document(**dict(row)) for row in db.execute(sql + " ORDER BY created_at DESC", args).fetchall()]


def reserve(owner, name, size):
    uid = uuid4().hex
    with closing(get_connection()) as db, db:
        lock_write(db, "uploads:" + owner)
        existing = db.execute("SELECT name FROM managed_documents WHERE owner=? AND collection=?",
                              (owner, settings.QDRANT_COLLECTION)).fetchall()
        if len(existing) >= 50 or any(row["name"].casefold() == name.casefold() for row in existing):
            return None
        db.execute("""INSERT INTO managed_documents (id,owner,collection,name,size,created_at,status)
                      VALUES (?,?,?,?,?,?,'uploading')""",
                   (uid, owner, settings.QDRANT_COLLECTION, name, size, datetime.now(timezone.utc).isoformat()))
    return uid


def begin_index(owner, uid, digest):
    with closing(get_connection()) as db, db:
        lock_write(db, "uploads:" + owner)
        if db.execute("SELECT id FROM managed_documents WHERE owner=? AND collection=? AND digest=?",
                      (owner, settings.QDRANT_COLLECTION, digest)).fetchone():
            return False
        return db.execute("""UPDATE managed_documents SET digest=?, status='indexing', received=size
                          WHERE owner=? AND collection=? AND id=? AND status='uploading'""",
                          (digest, owner, settings.QDRANT_COLLECTION, uid)).rowcount == 1


def update(owner, uid, status, received=None, chunks=0):
    # A late worker cannot republish an interrupted or revoked document.
    guard = {"ready": " AND status='indexing'", "uploading": " AND status='uploading'"}.get(status, "")
    with closing(get_connection()) as db, db:
        result = db.execute("""UPDATE managed_documents SET status=?, received=COALESCE(?,received), chunks=?
                               WHERE owner=? AND collection=? AND id=?""" + guard,
                            (status, received, chunks, owner, settings.QDRANT_COLLECTION, uid))
        if result.rowcount != 1:
            raise RuntimeError("Document is no longer available.")


def discard(owner, uid):
    with closing(get_connection()) as db, db:
        db.execute("DELETE FROM managed_documents WHERE owner=? AND collection=? AND id=?",
                   (owner, settings.QDRANT_COLLECTION, uid))


def recover_interrupted():
    # No jobs survive a restart of the single API worker. Never assume publication.
    with closing(get_connection()) as db, db:
        db.execute("""UPDATE managed_documents SET status='cleanup_required'
                      WHERE collection=? AND status IN ('uploading','indexing')""", (settings.QDRANT_COLLECTION,))
