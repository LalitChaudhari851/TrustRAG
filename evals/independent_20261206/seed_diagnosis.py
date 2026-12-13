"""Locate gold evidence lost before/after ranking for both archived splits, entirely offline."""
import json
import sqlite3
from run import CACHE, ROOT, TMP, HERE, index, processor, settings, search_enterprise_knowledge, rerank_documents
from evals.retrieval_dataset_schema import load_dataset
from qdrant_client import QdrantClient, models

src = CACHE/"index"
clone = TMP/"snapshot"
clone.mkdir()
(clone/"meta.json").write_bytes((src/"meta.json").read_bytes())
for path in src.rglob("storage.sqlite"):
    dest = clone/path.relative_to(src)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(path.as_uri()+"?mode=ro",uri=True) as source, sqlite3.connect(dest) as target:
        source.backup(target)
reference = QdrantClient(path=str(clone))
points, cursor = reference.scroll("enterprise_rag_v2",limit=1000,with_vectors=True,with_payload=True)
reference.close()
assert cursor is None and len(points)==197
processor.ensure_collection_exists(index,settings.QDRANT_COLLECTION)
index.upsert(settings.QDRANT_COLLECTION,[models.PointStruct(id=r.id,vector=r.vector,payload=r.payload) for r in points])
out = []
for case in load_dataset(str(ROOT/"evals/data/retrieval_golden_seed_v1.json")):
    if case.split not in ("dev","test"):
        continue
    pool = search_enterprise_knowledge(case.query,limit=15,hybrid=True)
    selected = rerank_documents(case.query,pool)
    before = [str(r["id"]) for r in pool]
    after = [str(r["id"]) for r in selected]
    gold = set(case.candidate_chunk_ids)
    out.append({"id":case.id,"split":case.split,"gold":sorted(gold),"candidates":before,"returned":after,
                "missed_by_candidate_search":sorted(gold-set(before)),
                "lost_in_reranking":sorted((gold&set(before))-set(after)),
                "negative_returned_passages":len(after) if not gold else None})
(HERE/"seed-diagnosis.json").write_text(json.dumps(out,indent=2),encoding="utf8")
