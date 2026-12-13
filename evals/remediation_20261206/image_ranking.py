"""Offline test-split validation using the dependencies installed in the release container."""
import json
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, "/app")
fixture = Path("/fixture")
shutil.copytree(fixture/"index","/tmp/seed-index")
shutil.copytree(fixture/"ranker-cache","/tmp/ranker-cache")
os.environ.update(QDRANT_CLUSTER_ENDPOINT="/tmp/seed-index", QDRANT_COLLECTION="enterprise_rag_v2",
    EMBEDDING_BACKEND="local", DENSE_EMBEDDING_MODEL="/fixture/container-model",
    BM25_MODEL_PATH=str(next((fixture/"bm25/models--Qdrant--bm25/snapshots").iterdir())),
    FLASHRANK_CACHE_DIR="/tmp/ranker-cache", HF_HUB_OFFLINE="1", OMP_NUM_THREADS="2",
    MKL_NUM_THREADS="2", LOGFIRE_SEND_TO_LOGFIRE="false", LANGSMITH_TRACING="false")
from app.services.retrieval.qdrant_service import search_enterprise_knowledge
from app.services.retrieval.ranking_service import rerank_documents

rows = []
for r in json.loads(Path("/dataset.json").read_text())["records"]:
    if r["split"] != "test":
        continue
    raw = search_enterprise_knowledge(r["query"],limit=30, hybrid=True)
    docs = rerank_documents(r["query"],raw,top_n=5,min_score=.08,relative_margin=.20)
    ids = [str(doc["id"]) for doc in docs]
    gold = set(r["candidate_chunk_ids"])
    rows.append({"id":r["id"],"returned":ids,"recall":len(gold.intersection(ids))/len(gold) if gold else None})
print("AUDIT_JSON="+json.dumps(rows))
