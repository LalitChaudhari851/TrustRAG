"""Compare local CPU scheduling and page-level evidence on a shared process."""
import json
import os
from pathlib import Path
import sys
import time
from unittest.mock import patch

out=Path(__file__).resolve().parent
sys.path.insert(0,str(out.parent/"independent_20261206"))
os.environ.update(LOGFIRE_TOKEN="", CHAT_DATABASE_URL="",DOCUMENT_ACCESS_MODE="shared",DOCUMENT_POLICY_FILE="")
import run
import torch
from app.services.retrieval import ranking_service

def test_fixture(name,path):
    run.FIX=json.loads(path.read_text())
    run.CASES=run.FIX["cases"]
    run.settings.QDRANT_COLLECTION=name
    run.TMP=run.TMP/name
    run.TMP.mkdir()
    info=run.build()
    assert not info["missing_sources"]
    rows=[]
    for case in run.CASES:
        query=case["query"]
        candidates=run.search_enterprise_knowledge(query,limit=30)
        selected=run.rerank_documents(query,candidates)
        rows.append(dict(id=case["id"],gold=case["gold"],query=query,
            raw=[d["source"] for d in candidates],ranked=[d["source"] for d in selected],
            docs=[{k:d.get(k) for k in ("source","content","id","section")} for d in candidates]))
    (out/(name+"-pool.json")).write_text(json.dumps(rows,indent=2))

start=time.perf_counter()
run.processor.ensure_collection_exists(run.index,run.settings.QDRANT_COLLECTION)
init=time.perf_counter()-start
test_fixture("development",out/"development.json")
profile={"init_s":init,"measurements":[]}
for threads in (torch.get_num_threads(),1,2):
    torch.set_num_threads(threads)
    for case in run.CASES:
        docs,ms=run.timed(run.search_enterprise_knowledge,case["query"],limit=30)
        selected,rank_ms=run.timed(run.rerank_documents,case["query"],docs)
        profile["measurements"].append(dict(threads=threads,id=case["id"],ms=ms,rank_ms=rank_ms,
            selected=[d["source"] for d in selected],**docs[0]["latency_stage"]))
    (out/"profile.json").write_text(json.dumps(profile,indent=2))
for name in ("nacre","peregrine","alder"):
    test_fixture(name,out.parent/"post_migration_20261212"/name/"fixture.json")
