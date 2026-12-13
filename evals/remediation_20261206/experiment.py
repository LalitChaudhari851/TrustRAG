"""Development-only paired candidate-depth experiment. No hosted inference."""
import json
import argparse
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path
from statistics import mean
root = Path(__file__).resolve().parents[2]
cache = root/"scratch/readiness-ir"
copy = Path(tempfile.mkdtemp(dir=root/"scratch"))/"index"
shutil.copytree(cache/"index", copy)
sys.path.insert(0,str(root))
os.environ.update(QDRANT_CLUSTER_ENDPOINT=str(copy),QDRANT_COLLECTION="enterprise_rag_v2",
    EMBEDDING_BACKEND="local",DENSE_EMBEDDING_MODEL=str(cache/"container-model"),HF_HUB_OFFLINE="1",
    BM25_MODEL_PATH=str(next((cache/"bm25/models--Qdrant--bm25/snapshots").iterdir())),
    FLASHRANK_CACHE_DIR=str(cache/"ranker-cache"),OMP_NUM_THREADS="2",MKL_NUM_THREADS="2",
    LOGFIRE_SEND_TO_LOGFIRE="false",LANGSMITH_TRACING="false")
from app.services.retrieval.qdrant_service import search_enterprise_knowledge
from app.services.retrieval.ranking_service import rerank_documents
from evals.retrieval_dataset_schema import load_dataset
from evals.retrieval_metrics import evaluate_single_query
parser = argparse.ArgumentParser()
parser.add_argument("--split", choices=["dev", "test"], default="dev")
split = parser.parse_args().split
results = []
for record in load_dataset(str(root/"evals/data/retrieval_golden_seed_v1.json")):
    if record.split!=split: continue
    for depth in (15,30):
        t=time.perf_counter()
        raw=search_enterprise_knowledge(record.query,limit=depth,hybrid=True)
        docs=rerank_documents(record.query,raw,top_n=5,min_score=.08,relative_margin=.20)
        metrics=evaluate_single_query(query_id=record.id,query_type=record.query_type,retrieved_docs=docs,
            candidate_chunk_ids=record.candidate_chunk_ids,relevance_grades=record.relevance_grades,
            sufficient_evidence_sets=record.sufficient_evidence_sets,score_floor=.08)
        results.append(dict(id=record.id,depth=depth,returned=len(docs),ms=1000*(time.perf_counter()-t),
                            candidate_hits=len(set(record.candidate_chunk_ids)&{r["id"] for r in raw}),metrics=metrics))
output = "candidate-depth.json" if split == "dev" else "candidate-depth-test.json"
Path(__file__).with_name(output).write_text(json.dumps(results,indent=2))
