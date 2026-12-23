"""Opt-in live browser test. Never use a workspace corpus or application key."""

from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import threading

from dotenv import dotenv_values
import uvicorn

ROOT = Path(__file__).resolve().parents[2]
DOCUMENTS = {
    "Kestrel operations.md": (
        "# Kestrel backup policy\n\n"
        "Kestrel stores encrypted backups in the Amber Vault for 45 days. "
        "At the end of the retention period, the storage service deletes each backup automatically. "
        "The Kestrel recovery team tests restores every Friday."
    ),
    "Willow handbook.md": (
        "# Willow support hours\n\n"
        "Willow is the visitor scheduling portal. Its help desk is open from "
        "09:00 to 16:00 UTC on weekdays. Visitors receive a confirmation by email."
    ),
}


def run(directory: Path) -> None:
    if os.getenv("TRUSTRAG_LIVE_GROQ") != "1":
        raise SystemExit("Live inference requires explicit opt-in.")
    token = os.getenv("GROQ_API_KEY") or dotenv_values(ROOT / ".env", interpolate=False).get("GROQ_API_KEY")
    if not token:
        raise SystemExit("Missing Groq credentials.")
    key = sys.stdin.readline().strip()
    if not key:
        raise SystemExit("Missing ephemeral test key.")
    policy = directory / "policy.json"
    policy.write_text(json.dumps({
        "keys": {hashlib.sha256(key.encode()).hexdigest(): "reader"},
        "subjects": {"reader": list(DOCUMENTS)},
    }), encoding="utf-8")
    docs = directory / "docs"
    docs.mkdir()
    for name, text in DOCUMENTS.items():
        (docs / name).write_text(text, encoding="utf-8")
    database = directory / "chat.db"
    os.environ.update(
        PYTHON_DOTENV_DISABLED="1", LANGSMITH_TRACING="false",
        LOGFIRE_SEND_TO_LOGFIRE="false", HF_HUB_OFFLINE="1",
        GROQ_API_KEY=token, GROQ_BASE_URL="https://api.groq.com",
        QDRANT_CLUSTER_ENDPOINT=":memory:", EMBEDDING_BACKEND="local",
        PROCESSED_DATA_DIR=str(directory / "processed"),
        AUTH_MODE="apikey", API_KEYS=key, DOCUMENT_ACCESS_MODE="restricted",
        DOCUMENT_POLICY_FILE=str(policy), ENABLE_EVAL_TRACE="false",
        SQLITE_DB_PATH=str(directory / "checkpoints.db"), FEEDBACK_DB_PATH=str(database),
        CHAT_DATABASE_URL="", DATABASE_URL="", RATE_LIMIT_STORAGE_URI="",
    )
    sys.path.insert(0, str(ROOT))
    from app.main import app
    from app.ingestion.processor import run_universal_ingestion

    run_universal_ingestion(str(docs))
    server = uvicorn.Server(uvicorn.Config(
        app, host="127.0.0.1", port=int(sys.argv[1]), access_log=False, lifespan="on"
    ))

    def stop_on_eof():
        sys.stdin.read()
        server.should_exit = True

    threading.Thread(target=stop_on_eof, daemon=True).start()
    server.run()
    if not server.started:
        raise SystemExit("Live API failed to start.")
    with closing(sqlite3.connect(database)) as db:
        turns = db.execute("SELECT COUNT(*), COUNT(DISTINCT thread_id) FROM thread_messages").fetchone()
        votes = db.execute("""
            SELECT COUNT(*) FROM feedback f JOIN thread_messages m ON f.message_id=m.id
            WHERE f.user_id=m.user_id AND m.role='assistant' AND f.rating='up'
                AND f.comment='Confirmed with the Kestrel policy.'
        """).fetchone()
        if turns != (4, 1) or votes != (1,):
            raise SystemExit("Expected one two-turn conversation and one saved vote.")
        print("Verified four saved messages in one thread and one owner-matched vote.")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="trustrag-live-") as work:
        run(Path(work))
