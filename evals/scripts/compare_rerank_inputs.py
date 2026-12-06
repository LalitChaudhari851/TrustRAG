"""Compare TinyBERT inputs on the same retrieved candidates, with no generation calls."""

import argparse
import hashlib
import json
import statistics
import time
from pathlib import Path

from app.config import settings
from app.services.retrieval.qdrant_service import client, search_enterprise_knowledge
from app.services.retrieval.ranking_service import rerank_documents
from evals.retrieval_dataset_schema import load_dataset, validate_records_against_qdrant
from evals.retrieval_metrics import aggregate_retrieval_metrics, evaluate_single_query


def compare(dataset, split):
    records = [r for r in load_dataset(dataset) if r.split == split]
    if not records or any(r.verification_status == "rejected" for r in records):
        raise ValueError("Select a nonempty split of eligible records.")
    check = validate_records_against_qdrant(records, client, settings.QDRANT_COLLECTION)
    if not check["all_verified"]:
        raise ValueError("The index is missing labeled evidence.")
    groups = {"passage": [], "section_and_passage": []}
    for index, record in enumerate(records):
        candidates = search_enterprise_knowledge(record.query, limit=15, hybrid=True)
        if index == 0:
            rerank_documents(record.query, candidates)
        for section in ((False, True) if index % 2 == 0 else (True, False)):
            start = time.perf_counter()
            docs = rerank_documents(record.query, candidates, include_section=section)
            elapsed = (time.perf_counter() - start) * 1000
            result = evaluate_single_query(
                query_id=record.id, query_type=record.query_type, retrieved_docs=docs,
                candidate_chunk_ids=record.candidate_chunk_ids, relevance_grades=record.relevance_grades,
                sufficient_evidence_sets=record.sufficient_evidence_sets, score_floor=settings.RERANKER_MIN_SCORE,
            )
            result["rerank_ms"] = round(elapsed, 2)
            groups["section_and_passage" if section else "passage"].append(result)
    return {
        "dataset_sha256": hashlib.sha256(Path(dataset).read_bytes()).hexdigest(),
        "split": split, "count": len(records), "collection": settings.QDRANT_COLLECTION,
        "points": client.count(settings.QDRANT_COLLECTION).count, "checked_ids": check["found"],
        "candidate_limit": 15, "top_n": 5, "min_score": settings.RERANKER_MIN_SCORE,
        "relative_margin": settings.RERANKER_RELATIVE_MARGIN,
        "unverified_records": sum(r.verification_status != "verified_human" for r in records),
        "variants": {name: {"metrics": aggregate_retrieval_metrics(rows),
                            "median_rerank_ms": statistics.median(r["rerank_ms"] for r in rows),
                            "queries": rows} for name, rows in groups.items()},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", default="evals/data/retrieval_golden_seed_v1.json")
    parser.add_argument("--split", required=True, choices=["dev", "test"])
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = compare(args.dataset, args.split)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf8")
