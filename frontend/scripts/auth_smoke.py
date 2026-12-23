"""Loopback-only test server with disposable credentials and isolated storage."""

import hashlib
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import threading

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def run(directory: Path) -> None:
    keys = [sys.stdin.readline().strip() for _ in range(3)]
    if not all(keys) or len(set(keys)) != 3:
        raise ValueError("Expected three distinct temporary keys")
    subjects = ["reader-a", "reader-b"]
    policy = directory / "policy.json"
    policy.write_text(json.dumps({
        "keys": {hashlib.sha256(k.encode()).hexdigest(): s for k, s in zip(keys, subjects)},
        "subjects": {s: [] for s in subjects},
        "upload_subjects": [subjects[0]],
    }), encoding="utf-8")
    os.environ.update(
        PYTHON_DOTENV_DISABLED="1",
        LOGFIRE_SEND_TO_LOGFIRE="false",
        LANGSMITH_TRACING="false",
        HF_HUB_OFFLINE="1",
        QDRANT_CLUSTER_ENDPOINT=":memory:",
        EMBEDDING_BACKEND="local",
        GROQ_API_KEY="offline-placeholder",
        AUTH_MODE="apikey",
        API_KEYS=",".join(keys),
        DOCUMENT_ACCESS_MODE="restricted",
        DOCUMENT_POLICY_FILE=str(policy),
        FEEDBACK_DB_PATH=str(directory / "history.db"),
        SQLITE_DB_PATH=str(directory / "checkpoints.db"),
        CHAT_DATABASE_URL="",
        DATABASE_URL="",
    )
    from app.main import app
    from app.api.auth import document_policy
    from app.models.feedback_db import init_feedback_db, upsert_thread

    # Only this disposable test process has provider doubles. No model requests.
    from app.api.routes import chat
    from app.ingestion import processor
    from app.ingestion.chunking import splitter
    from qdrant_client import models
    from types import SimpleNamespace
    import time

    def fixture_guard(question):
        if question.lower() == "hello":
            return False, ""
        return True, "Test policy refusal."

    def fixture_gateway(**kwargs):
        greeting = "Continuing" if "Hello from the test stream." in kwargs["messages"][0]["content"] else "Hello"
        for part in (greeting, " from the test stream."):
            yield SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content=part))])
            if part == greeting:
                time.sleep(2)

    chat.guard = fixture_guard
    chat.execute_gateway_chat = fixture_gateway
    # Keep document HTTP checks independent of downloaded weights or provider credentials.
    processor.get_embedding_identity = lambda: "test"
    processor.get_embedding_dim = lambda: 2
    processor.embed_texts = lambda texts: [[1., 0.] for _ in texts]
    processor.embed_sparse_texts = lambda texts: [
        models.SparseVector(indices=[1], values=[1.]) for _ in texts
    ]
    splitter.count_tokens = lambda text: len(text.split())
    init_feedback_db()
    identity = document_policy.identities[hashlib.sha256(keys[0].encode()).hexdigest()]
    upsert_thread("sample", identity, "Compare indexing methods")
    # Skip the provider catalog and model startup. Exercise unmodified HTTP handlers.
    server = uvicorn.Server(uvicorn.Config(
        app, host="127.0.0.1", port=int(sys.argv[1]), lifespan="off", access_log=False
    ))

    def stop_on_eof():
        sys.stdin.read()
        server.should_exit = True

    threading.Thread(target=stop_on_eof, daemon=True).start()
    server.run()


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        run(Path(directory))
