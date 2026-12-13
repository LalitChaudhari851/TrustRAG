"""Local-only stage replay of the archived 197-point index in a private copy."""
import json
import os
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

out = Path(__file__).resolve().parent
root = out.parents[1]
sys.path.insert(0, str(root))
cache = root/"scratch/readiness-ir"
scratch = Path(tempfile.mkdtemp(dir=root/"scratch"))
shutil.copytree(cache/"index", scratch/"index")
os.environ.update(QDRANT_CLUSTER_ENDPOINT=str(scratch/"index"), QDRANT_COLLECTION="enterprise_rag_v2",
    EMBEDDING_BACKEND="local", DENSE_EMBEDDING_MODEL=str(cache/"container-model"),
    BM25_MODEL_PATH=str(next((cache/"bm25/models--Qdrant--bm25/snapshots").iterdir())),
    FLASHRANK_CACHE_DIR=str(cache/"ranker-cache"), HF_HUB_OFFLINE="1", OMP_NUM_THREADS="2",
    MKL_NUM_THREADS="2", LOGFIRE_SEND_TO_LOGFIRE="false", LANGSMITH_TRACING="false",
    LOGFIRE_TOKEN="", CHAT_DATABASE_URL="", DATABASE_URL="", DOCUMENT_ACCESS_MODE="shared",
    SQLITE_DB_PATH=str(scratch/"graph.db"), FEEDBACK_DB_PATH=str(scratch/"threads.db"))
os.chdir(scratch)
from app.services.retrieval import qdrant_service as q, ranking_service as rank
from app.agents.pipeline import execute_rag_pipeline
from types import SimpleNamespace as Obj

def normalized(s):
    return re.sub(r"\s+", " ", s).strip().casefold()

points, cursor = q.client.scroll("enterprise_rag_v2",limit=1000,with_payload=True)
assert cursor is None and len(points)==197
texts = {str(p.id):normalized(p.payload["text"]) for p in points}
ranker = rank._get_ranker()
original = ranker.rerank
rows=[]
for case in json.loads((out.parent/"data/retrieval_golden_seed_v1.json").read_text())["records"]:
    gold=case["candidate_chunk_ids"]
    row=dict(id=case["id"],split=case["split"],type=case["query_type"],gold=gold,search=[],rank=[])
    row["missing_ids"]=[g for g in gold if g not in texts]
    row["quote_matches"]=[[k for k,t in texts.items() if normalized(v) in t] for v in case["evidence_quotes"]]
    def search(query, **kw):
        start=time.perf_counter()
        candidates=q.search_enterprise_knowledge(query,**kw)
        row["search"].append(dict(ms=(time.perf_counter()-start)*1000,ids=[str(c["id"]) for c in candidates]))
        return candidates
    def rerank(query, docs, **kw):
        scores=[]
        def capture(request):
            results=original(request)
            scores.extend([str(docs[int(r["id"])]["id"]),float(r["score"])] for r in results)
            return results
        start=time.perf_counter()
        with patch.object(ranker,"rerank",capture):
            selected=rank.rerank_documents(query,docs,**kw)
        row["rank"].append(dict(ms=(time.perf_counter()-start)*1000,scores=scores,
                                selected=[str(r["id"]) for r in selected]))
        return selected
    data=execute_rag_pipeline(case["query"],return_trace=True,search_fn=search,rerank_fn=rerank,
        guard_fn=lambda *_:(False,None),llm_fn=lambda **kw:Obj(choices=[Obj(message=Obj(content="fixture"))]))
    row["raw"]=row["search"][0]["ids"]
    row["final"]=[d["id"] for d in data["retrieval_trace"]]
    row["loss"]={}
    scores=dict(row["rank"][0]["scores"])
    for gid in set(gold)-set(row["final"]):
        if gid not in row["raw"]:
            reason="outside_30"
        elif scores[gid]<.08:
            reason="floor"
        elif scores[gid]<max(scores.values())*.8:
            reason="margin"
        else:
            reason="cap"
        row["loss"][gid]=reason
    rows.append(row)
    (out/"seed.json").write_text(json.dumps(rows,indent=2))
q.client.close()
