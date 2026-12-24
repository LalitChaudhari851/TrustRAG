"""Offline retrieval & reranker generalization benchmark (zero network, zero Groq credits)."""
import json
import os
import sys
import time
import uuid
from pathlib import Path

root = Path("/app") if Path("/app/app").is_dir() else Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root))

os.environ["QDRANT_CLUSTER_ENDPOINT"] = ":memory:"
os.environ["EMBEDDING_BACKEND"] = "local"
os.environ["AUTH_MODE"] = "none"
os.environ["LOGFIRE_SEND_TO_LOGFIRE"] = "false"
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["HF_HUB_OFFLINE"] = "1"

from qdrant_client import QdrantClient, models
from app.services.retrieval import embedding, qdrant_service, ranking_service
from app.agents import pipeline

DATASET = Path(__file__).parent / "dataset.json"
OUT = Path(__file__).parent / (sys.argv[1] if len(sys.argv) > 1 else "baseline.json")


def build_index(docs):
    qc = QdrantClient(":memory:")
    dim = embedding.get_embedding_dim()
    col = "eval_v1_1"
    qc.create_collection(
        col,
        vectors_config={"dense": models.VectorParams(size=dim, distance=models.Distance.COSINE)},
        sparse_vectors_config={"sparse": models.SparseVectorParams(modifier=models.Modifier.IDF)},
    )
    texts = [d["text"] for d in docs]
    dense = embedding.embed_texts(texts)
    sparse = embedding.embed_sparse_texts(texts)
    pts = []
    for d, dv, sv in zip(docs, dense, sparse):
        payload = {
            "text": d["text"],
            "source": d["source"],
            "source_type": d["source_type"],
            "section": d["section"],
            "chunk_index": 0,
        }
        if d["managed"]:
            payload["managed_upload"] = True
        pts.append(models.PointStruct(
            id=str(uuid.uuid5(uuid.NAMESPACE_DNS, d["id"])),
            vector={"dense": dv, "sparse": sv},
            payload=payload,
        ))
    qc.upsert(col, pts, wait=True)
    return qc, col


def run():
    data = json.loads(DATASET.read_text(encoding="utf-8"))
    qc, col = build_index(data["documents"])
    qdrant_service.client = qc
    qdrant_service.settings.QDRANT_COLLECTION = col
    qdrant_service.settings.HYBRID_SEARCH = True

    alpha_sources = [d["source"] for d in data["documents"] if d["owner"] == "alpha" and not d["managed"]]
    alpha_uploads = [d["source_type"] for d in data["documents"] if d["owner"] == "alpha" and d["managed"]]
    alpha_filter = models.Filter(should=[
        models.Filter(
            must=[models.FieldCondition(key="source", match=models.MatchAny(any=alpha_sources))],
            must_not=[models.FieldCondition(key="managed_upload", match=models.MatchValue(value=True))],
        ),
        models.Filter(must=[
            models.FieldCondition(key="managed_upload", match=models.MatchValue(value=True)),
            models.FieldCondition(key="source_type", match=models.MatchAny(any=alpha_uploads)),
        ]),
    ])

    def search_fn(query, limit=30, hybrid=None, query_filter=None):
        return qdrant_service.search_enterprise_knowledge(
            query, limit=limit, hybrid=hybrid, query_filter=alpha_filter
        )

    # Warm up models
    _ = search_fn("warmup query", limit=5)
    _ = ranking_service.rerank_documents("warmup", [{"id": "w", "content": "warmup text", "section": "s"}])

    rows = []
    latencies = []
    rerank_fn_count = 0
    rerank_eligible = 0
    for item in data["queries"]:
        q = item["q"]
        t0 = time.perf_counter()
        raw = search_fn(q, limit=30)
        dense = search_fn(q, limit=10, hybrid=False)
        selected_rerank = ranking_service.rerank_documents(q, raw, top_n=5)
        # Replicate current pipeline selection logic (without requiring auth.document_policy)
        selected = list(selected_rerank)
        recovery = "reranker" if selected else "none"
        if hasattr(pipeline, "select_with_recovery"):
            selected, recovery = pipeline.select_with_recovery(
                q, raw, selected_rerank, lambda text: search_fn(text, limit=10, hybrid=False),
                ranking_service.rerank_documents, mode="tinybert",
            )
        else:
            if not selected and any((d.get("source_type") or "").startswith("managed:") for d in raw[:5]):
                sq = pipeline.semantic_query(q, raw) if hasattr(pipeline, "semantic_query") else q
                d_hits = search_fn(sq, limit=10, hybrid=False) if sq != q else dense
                rec = pipeline.semantic_upload_matches(raw, d_hits) if hasattr(pipeline, "semantic_upload_matches") else []
                if rec:
                    selected = rec
                    recovery = "legacy_upload_only"
        ms = (time.perf_counter() - t0) * 1000.0
        latencies.append(ms)

        raw_top5 = [d["source"] for d in raw[:5]]
        dense_top5 = [d["source"] for d in dense[:5]]
        sel_sources = [d["source"] for d in selected]
        gold = set(item["gold"])
        rerank_sources = [d["source"] for d in selected_rerank]

        # Measure reranker raw top-1 score for diagnostic transparency
        diag = ranking_service.rerank_documents(q, raw, top_n=1, min_score=0.0, relative_margin=1.0)
        tiny_top1 = float(diag[0]["rerank_score"]) if diag else 0.0
        tiny_top1_src = diag[0]["source"] if diag else None

        dense_top1 = float(dense[0]["score"]) if dense else 0.0
        dense_top1_src = dense[0]["source"] if dense else None

        gold_in_raw5 = bool(gold and gold.issubset(set(raw_top5)))
        gold_in_dense5 = bool(gold and gold.issubset(set(dense_top5)))
        gold_in_sel = bool(gold and gold.issubset(set(sel_sources)))
        gold_hit_any = bool(gold and gold.intersection(set(sel_sources)))
        gold_in_rerank = bool(gold and gold.issubset(set(rerank_sources)))

        if item["answerable"]:
            if gold_in_raw5 or gold_in_dense5:
                rerank_eligible += 1
                if not gold_in_rerank:
                    rerank_fn_count += 1
            abstain_ok = None
        else:
            abstain_ok = len(selected) == 0

        leaked = "Beta_Acquisition_Memo.txt" in sel_sources or "Beta_Acquisition_Memo.txt" in raw_top5
        rows.append({
            "id": item["id"],
            "group": item["group"],
            "domain": item["domain"],
            "q": q,
            "answerable": item["answerable"],
            "gold": item["gold"],
            "raw_top5": raw_top5,
            "dense_top1": round(dense_top1, 4),
            "dense_top1_src": dense_top1_src,
            "tiny_top1": round(tiny_top1, 4),
            "tiny_top1_src": tiny_top1_src,
            "selected": sel_sources,
            "recovery": recovery,
            "recall5_raw": gold_in_raw5 if item["answerable"] else None,
            "recall5_selected": gold_in_sel if item["answerable"] else None,
            "hit_any": gold_hit_any if item["answerable"] else None,
            "abstain_ok": abstain_ok,
            "leaked_other_user": leaked,
            "latency_ms": round(ms, 1),
        })

    ans = [r for r in rows if r["answerable"]]
    unans = [r for r in rows if not r["answerable"]]
    para = [r for r in ans if r["group"] in ("paraphrase", "informal", "typo", "short", "holdout")]
    lat_sorted = sorted(latencies)
    p95 = lat_sorted[min(len(lat_sorted) - 1, int(len(lat_sorted) * 0.95))]
    summary = {
        "n_answerable": len(ans),
        "n_unanswerable": len(unans),
        "raw_recall5": round(sum(r["recall5_raw"] for r in ans) / len(ans), 4),
        "selected_recall5": round(sum(r["recall5_selected"] for r in ans) / len(ans), 4),
        "paraphrase_success": round(sum(r["recall5_selected"] for r in para) / len(para), 4),
        "reranker_fn_rate": round(rerank_fn_count / max(1, rerank_eligible), 4),
        "reranker_fn_count": rerank_fn_count,
        "reranker_eligible": rerank_eligible,
        "abstention_accuracy": round(sum(r["abstain_ok"] for r in unans) / len(unans), 4),
        "false_positive_retrieval": round(sum(not r["abstain_ok"] for r in unans) / len(unans), 4),
        "cross_user_leaks": sum(r["leaked_other_user"] for r in rows),
        "mean_latency_ms": round(sum(latencies) / len(latencies), 1),
        "p95_latency_ms": round(p95, 1),
    }
    OUT.write_text(json.dumps({"summary": summary, "rows": rows}, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print("\nFAILURES / DIAGNOSTICS:")
    for r in rows:
        ok = r["recall5_selected"] if r["answerable"] else r["abstain_ok"]
        if not ok:
            print(f"  [{r['id']}] ({r['group']}/{r['domain']}) q={r['q']!r} "
                  f"gold={r['gold']} d1={r['dense_top1']}({r['dense_top1_src']}) "
                  f"t1={r['tiny_top1']}({r['tiny_top1_src']}) sel={r['selected']} rec={r['recovery']}")


if __name__ == "__main__":
    run()
