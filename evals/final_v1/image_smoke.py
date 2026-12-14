"""Run INSIDE the candidate API image with the local model cache mounted read-only."""

import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, "/app")
tmp = Path(tempfile.mkdtemp())
os.chdir(tmp)
fixture = Path("/fixture")
# The ingestion tokenizer also resolves this model ID independently of the encoder.
Path("sentence-transformers").mkdir()
Path("sentence-transformers/all-mpnet-base-v2").symlink_to(
    fixture / "container-model", target_is_directory=True
)
docs = tmp / "docs"
docs.mkdir()
(docs / "guide.txt").write_text(
    "The Alder platform retains rejected manifests for exactly 37 hours. The Alder registry mirror serves on TCP port 7447.",
    encoding="utf8",
)
(docs / "other.txt").write_text(
    "The second project has private label TEST-OTHER-ONLY.", encoding="utf8"
)
key = "local-validation-only"
policy = tmp / "grants.json"
policy.write_text(
    json.dumps(
        {
            "keys": {hashlib.sha256(key.encode()).hexdigest(): "viewer"},
            "subjects": {"viewer": ["guide.txt"]},
        }
    )
)
os.environ.update(
    QDRANT_CLUSTER_ENDPOINT=":memory:",
    QDRANT_COLLECTION="smoke",
    AUTH_MODE="apikey",
    API_KEYS=key,
    DOCUMENT_ACCESS_MODE="restricted",
    DOCUMENT_POLICY_FILE=str(policy),
    SQLITE_DB_PATH=str(tmp / "ck.db"),
    FEEDBACK_DB_PATH=str(tmp / "chat.db"),
    PROCESSED_DATA_DIR=str(tmp / "processed"),
    EMBEDDING_BACKEND="local",
    DENSE_EMBEDDING_MODEL=str(fixture / "container-model"),
    BM25_MODEL_PATH=str(
        next((fixture / "bm25/models--Qdrant--bm25/snapshots").iterdir())
    ),
    FLASHRANK_CACHE_DIR=str(fixture / "ranker-cache"),
    HF_HUB_OFFLINE="1",
    LOGFIRE_SEND_TO_LOGFIRE="false",
    LANGSMITH_TRACING="false",
    ENABLE_EVAL_TRACE="false",
)
from importlib.metadata import version

from fastapi.testclient import TestClient

from app import main
from app.config import settings
from app.ingestion import processor
from app.services.retrieval.qdrant_service import client

report = {
    "runtime": {
        k: version(k)
        for k in [
            "litellm",
            "langsmith",
            "langgraph-sdk",
            "meteorjson",
            "langgraph-checkpoint-postgres",
        ]
    }
}
with TestClient(main.app) as api:
    report["health"] = api.get("/").status_code
    report["empty"] = api.get("/ready").status_code
    processor.ensure_collection_exists(client, settings.QDRANT_COLLECTION)
    for _ in range(2):
        processor.process_directory(
            str(docs), "fixture", client, settings.QDRANT_COLLECTION
        )
    report["points"] = client.count(settings.QDRANT_COLLECTION).count
    report["ready"] = api.get("/ready").status_code
    report["unauth"] = api.post("/query", json={"q": "hello"}).status_code
    headers = {"X-API-Key": key, "X-Eval-Trace": "true"}
    for endpoint, q, fact in [
        ("/query", "How long are rejected manifests retained on Alder?", "37"),
        (
            "/v1/chat/stream",
            "What TCP port does the Alder registry mirror use?",
            "7447",
        ),
    ]:
        r = api.post(endpoint, headers=headers, json={"q": q})
        forbidden = "TEST-OTHER-ONLY" in r.text or "other.txt" in r.text
        if endpoint == "/query":
            data = r.json()
            answer = data.get("answer", "")
            trace = "retrieval_trace" in data
        else:
            events = [
                (s.splitlines()[0][7:], json.loads(s.splitlines()[1][6:]))
                for s in r.text.split("\n\n")
                if s.startswith("event:")
            ]
            answer = "".join(v["delta"] for n, v in events if n == "token")
            trace = any(n == "trace" for n, v in events)
            data = next((v for n, v in events if n == "done"), {})
            report["events"] = [n for n, v in events]
        report[endpoint] = dict(
            http=r.status_code,
            answer=answer[:250] if not forbidden else "REDACTED",
            fact_present=fact in answer,
            cited=bool(data.get("cited_source_ids")),
            trace=trace,
            forbidden=forbidden,
            model=data.get("model_used"),
            guard=data.get("guard_model_used"),
            outcome=data.get("outcome"),
        )
    report["threads"] = len(api.get("/v1/threads", headers=headers).json())
print("V1_RESULT=" + json.dumps(report))
assert (
    report["health"],
    report["empty"],
    report["ready"],
    report["points"],
    report["unauth"],
) == (200, 503, 200, 2, 401)
for endpoint in ("/query", "/v1/chat/stream"):
    r = report[endpoint]
    assert (
        r["http"] == 200
        and r["fact_present"]
        and r["cited"]
        and not r["trace"]
        and not r["forbidden"]
        and r["outcome"] == "generated"
    )
assert report["threads"] == 1
