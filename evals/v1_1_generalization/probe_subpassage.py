"""Diagnostic: compare whole-chunk vs sub-passage cosine similarity on fictional dataset."""
import json
import os
import re
import sys
import numpy as np
from pathlib import Path

root = Path("/app") if Path("/app/app").is_dir() else Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))

os.environ["QDRANT_CLUSTER_ENDPOINT"] = ":memory:"
os.environ["EMBEDDING_BACKEND"] = "local"
os.environ["AUTH_MODE"] = "none"
os.environ["LOGFIRE_SEND_TO_LOGFIRE"] = "false"
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["HF_HUB_OFFLINE"] = "1"

from app.services.retrieval import embedding

def split_spans(text):
    """Split a chunk into compact overlapping semantic units (headings/lines/sentences)."""
    raw_lines = [ln.strip() for ln in re.split(r"\n+|(?<=[.!?])\s+", text) if ln.strip()]
    spans = []
    for ln in raw_lines:
        if len(ln) >= 12:
            spans.append(ln)
    # Also include adjacent 2-span windows to capture heading+body or label+value
    for i in range(len(raw_lines) - 1):
        pair = f"{raw_lines[i]} {raw_lines[i+1]}"
        if 20 <= len(pair) <= 450:
            spans.append(pair)
    return spans or [text[:450]]

def cos_sim(q_vec, m_vecs):
    q = np.asarray(q_vec, dtype=np.float32)
    m = np.asarray(m_vecs, dtype=np.float32)
    q /= max(np.linalg.norm(q), 1e-12)
    m /= np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-12)
    return m @ q

data = json.loads(Path("/evals/dataset.json").read_text(encoding="utf-8"))
docs = [d for d in data["documents"] if d["owner"] == "alpha"]
span_texts, span_src = [], []
for d in docs:
    for s in split_spans(d["text"]):
        span_texts.append(s)
        span_src.append(d["source"])

span_vecs = embedding.embed_texts(span_texts)
q_vecs = embedding.embed_texts([q["q"] for q in data["queries"]])

print(f"Total spans across {len(docs)} alpha docs: {len(span_texts)}")
print(f"{'ID':<4} {'GRP':<12} {'GOLD_MATCH':<10} {'TOP1_COS':<8} {'TOP1_SRC':<27} {'GOLD_COS':<8} {'MARGIN':<7}")
ans_gold_cos = []
ans_hit = 0
ans_n = 0
unans_max = []
for q, qv in zip(data["queries"], q_vecs):
    sims = cos_sim(qv, span_vecs)
    best_by_src = {}
    for src, s in zip(span_src, sims):
        if src not in best_by_src or s > best_by_src[src]:
            best_by_src[src] = float(s)
    ranked = sorted(best_by_src.items(), key=lambda x: x[1], reverse=True)
    top1_src, top1_s = ranked[0]
    gap = top1_s - (ranked[1][1] if len(ranked) > 1 else 0.0)
    if q["answerable"]:
        ans_n += 1
        gold_s = min(best_by_src.get(g, 0.0) for g in q["gold"])
        ans_gold_cos.append(gold_s)
        hit = top1_src in q["gold"]
        if hit:
            ans_hit += 1
        print(f"{q['id']:<4} {q['group']:<12} {str(hit):<10} {top1_s:<8.4f} {top1_src:<27} {gold_s:<8.4f} {gap:<7.4f}")
    else:
        unans_max.append(top1_s)
        print(f"{q['id']:<4} {q['group']:<12} {'UNANS':<10} {top1_s:<8.4f} {top1_src:<27} {'-':<8} {gap:<7.4f}")

print(f"\nAnswerable sub-passage top-1 hit: {ans_hit}/{ans_n} ({ans_hit/ans_n:.1%})")
print(f"Answerable gold min={min(ans_gold_cos):.4f}, p10={np.percentile(ans_gold_cos,10):.4f}, median={np.median(ans_gold_cos):.4f}")
print(f"Unanswerable max={max(unans_max):.4f}, median={np.median(unans_max):.4f}")
