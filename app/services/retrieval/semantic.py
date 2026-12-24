"""Domain-agnostic sub-passage semantic verification using the active dense encoder.

Keeps cosine similarity strictly separate from RRF rank scores and cross-encoder
logits. Used only as bounded recovery when the cross-encoder drops semantically
relevant authorized passages, never to bypass authorization or return unrelated
documents.
"""
from __future__ import annotations

from collections import OrderedDict
from hashlib import sha256
from threading import Lock
import re
from typing import Callable, Iterable

import numpy as np

from app.services.retrieval.embedding import embed_texts

_SPAN_SPLIT = re.compile(r"\n+|(?<=[.!?])\s+")
_MAX_CANDIDATES = 10
_MAX_SPANS_PER_DOC = 20
_MAX_SPAN_CHARS = 450
_SPAN_CACHE_SIZE = 2048
_span_cache: OrderedDict[str, list[float]] = OrderedDict()
_span_cache_lock = Lock()


def _cached_embed_spans(texts: list[str], embed_fn: Callable[[list[str]], list[list[float]]]) -> list[list[float]]:
    """Cache individual span vectors by SHA-256 hash when using the default encoder.

    No document metadata or user identity is stored; callers still authorize all
    candidate documents before calling recover_semantic_matches.
    """
    from app.services.retrieval import embedding

    if embed_fn is not embedding.embed_texts:
        return embed_fn(texts)
    keys = [sha256(t.encode("utf-8")).hexdigest() for t in texts]
    results: list[list[float] | None] = [None] * len(texts)
    missing_idx: list[int] = []
    missing_txt: list[str] = []
    with _span_cache_lock:
        for i, key in enumerate(keys):
            vec = _span_cache.get(key)
            if vec is not None:
                _span_cache.move_to_end(key)
                results[i] = vec
            else:
                missing_idx.append(i)
                missing_txt.append(texts[i])
    if missing_txt:
        computed = embed_fn(missing_txt)
        if len(computed) != len(missing_txt):
            return []
        with _span_cache_lock:
            for i, vec in zip(missing_idx, computed):
                results[i] = vec
                key = keys[i]
                _span_cache[key] = vec
                _span_cache.move_to_end(key)
                while len(_span_cache) > _SPAN_CACHE_SIZE:
                    _span_cache.popitem(last=False)
    return [r for r in results if r is not None]


def split_semantic_spans(text: str, *, max_spans: int = _MAX_SPANS_PER_DOC) -> list[str]:
    """Split a chunk into compact single spans and adjacent heading/body pairs."""
    cleaned = (text or "").strip()
    if not cleaned:
        return []
    lines = [part.strip() for part in _SPAN_SPLIT.split(cleaned) if len(part.strip()) >= 12]
    if not lines:
        return [cleaned[:_MAX_SPAN_CHARS]]
    spans: list[str] = []
    for line in lines:
        spans.append(line[:_MAX_SPAN_CHARS])
        if len(spans) >= max_spans:
            return spans
    for first, second in zip(lines, lines[1:]):
        pair = f"{first} {second}"
        if 20 <= len(pair) <= _MAX_SPAN_CHARS:
            spans.append(pair)
            if len(spans) >= max_spans:
                break
    return spans


def _cosine_scores(query_vec: list[float], span_vecs: list[list[float]]) -> np.ndarray:
    q = np.asarray(query_vec, dtype=np.float32)
    m = np.asarray(span_vecs, dtype=np.float32)
    q /= max(float(np.linalg.norm(q)), 1e-12)
    m /= np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-12)
    return m @ q


def recover_semantic_matches(
    query: str,
    hybrid_candidates: list[dict],
    dense_candidates: list[dict] | None = None,
    *,
    embed_fn: Callable[[list[str]], list[list[float]]] | None = None,
    min_span_cosine: float = 0.36,
    strong_cosine: float = 0.55,
    min_source_margin: float = 0.08,
    relative_delta: float = 0.06,
    top_n: int = 3,
) -> list[dict]:
    """Recover semantically matched authorized passages via sub-passage cosine similarity.

    Works identically for operator-indexed and user-uploaded documents. Every
    candidate must already be authorized and come from the hybrid shortlist (or
    overlapping top dense hits). Returns [] when no passage clears both the
    absolute cosine floor and ambiguity check.
    """
    if not query.strip() or not hybrid_candidates:
        return []

    pool: list[dict] = []
    seen_ids: set = set()
    dense_rank_by_id: dict[str, tuple[int, float]] = {}
    if dense_candidates:
        for rank, doc in enumerate(dense_candidates[:10]):
            did = doc.get("id")
            if did is not None:
                dense_rank_by_id[str(did)] = (rank, float(doc.get("score") or 0.0))

    # Build bounded authorized pool prioritizing the hybrid shortlist.
    for doc in hybrid_candidates[:_MAX_CANDIDATES]:
        content = (doc.get("content") or "").strip()
        if not content:
            continue
        key = str(doc.get("id")) if doc.get("id") is not None else (doc.get("source"), content[:120])
        if key not in seen_ids:
            seen_ids.add(key)
            pool.append(doc)

    if not pool:
        return []

    span_texts: list[str] = []
    span_owners: list[int] = []
    for idx, doc in enumerate(pool):
        section = (doc.get("section") or "").strip()
        content = (doc.get("content") or "").strip()
        body = f"{section}\n{content}" if section and section not in content[:120] else content
        for span in split_semantic_spans(body):
            span_texts.append(span)
            span_owners.append(idx)

    if not span_texts:
        return []

    active_embed = embed_fn or embed_texts
    if active_embed is embed_texts:
        q_vec = active_embed([query])[0]
        s_vecs = _cached_embed_spans(span_texts, active_embed)
        if len(s_vecs) != len(span_texts):
            return []
        sims = _cosine_scores(q_vec, s_vecs)
    else:
        vectors = active_embed([query, *span_texts])
        if len(vectors) != len(span_texts) + 1:
            return []
        sims = _cosine_scores(vectors[0], vectors[1:])

    best_per_doc: dict[int, float] = {}
    for idx, score in zip(span_owners, sims):
        val = float(score)
        if idx not in best_per_doc or val > best_per_doc[idx]:
            best_per_doc[idx] = val

    if not best_per_doc:
        return []

    # Group best score per distinct source to check top-source margin against noise.
    best_per_source: dict[str, float] = {}
    for idx, val in best_per_doc.items():
        src = str(pool[idx].get("source") or f"doc-{idx}")
        if src not in best_per_source or val > best_per_source[src]:
            best_per_source[src] = val

    ranked_sources = sorted(best_per_source.items(), key=lambda x: x[1], reverse=True)
    top1_source, top1_score = ranked_sources[0]
    second_score = ranked_sources[1][1] if len(ranked_sources) > 1 else 0.0
    source_margin = top1_score - second_score

    if top1_score < min_span_cosine:
        return []

    # Check whether the winning document is also corroborated by whole-chunk dense retrieval.
    top_doc_idx = max(best_per_doc, key=best_per_doc.get)
    top_doc = pool[top_doc_idx]
    top_doc_id = str(top_doc.get("id")) if top_doc.get("id") is not None else ""
    dense_hit = dense_rank_by_id.get(top_doc_id)
    dense_corroborated = dense_hit is not None and dense_hit[0] < 3 and dense_hit[1] >= 0.35
    is_upload = (top_doc.get("source_type") or "").startswith("managed:")

    # On large operator corpora, reject isolated sub-passage spikes lacking dense top-5 agreement
    # (prevents incidental keyword/affiliation fragments from overriding an abstention).
    if dense_candidates and not is_upload and (dense_hit is None or dense_hit[0] >= 5) and top1_score < 0.72:
        return []

    # Require a strong cosine match, clear source separation, or strong dense corroboration.
    if not (top1_score >= strong_cosine and (source_margin >= min_source_margin or dense_corroborated)):
        if not (source_margin >= min_source_margin and top1_score >= min_span_cosine and (is_upload or dense_corroborated)):
            return []
        if not is_upload and top1_score < 0.48:
            return []

    cutoff = max(min_span_cosine, top1_score - relative_delta)
    ranked_docs = sorted(best_per_doc.items(), key=lambda x: x[1], reverse=True)
    recovered: list[dict] = []
    for idx, score in ranked_docs:
        if score < cutoff:
            break
        copy = dict(pool[idx])
        copy["semantic_span_score"] = round(score, 4)
        copy["retrieval_recovery"] = "semantic_span"
        recovered.append(copy)
        if len(recovered) >= top_n:
            break
    return recovered


def compound_clauses(query: str) -> list[str]:
    """Split an explicit two-part question or action request joined by 'and'."""
    parts = re.split(
        r",?\s+and\s+(?=(?:which|what|how|where|who|when|why|push|pull|deploy|configure|start|stop|run|list|explain|summarize)\b)",
        query.strip(),
        maxsplit=1,
        flags=re.I,
    )
    if len(parts) != 2:
        return []
    left, right = parts[0].strip(), parts[1].strip()
    if len(left.split()) < 3 or len(right.split()) < 2:
        return []
    # Preserve the subject prefix for verb-led continuations like "How do I build X and push it..."
    if re.match(r"^(?:push|pull|deploy|configure|start|stop|run|list|explain|summarize)\b", right, re.I):
        m = re.match(r"^(how (?:do|can|to) (?:i|we|you)\s+)", left, re.I)
        if m:
            right = f"{m.group(1)}{right}"
    return [left, right]


def merge_unique_docs(primary: Iterable[dict], extra: Iterable[dict], *, limit: int = 5) -> list[dict]:
    merged: list[dict] = []
    seen: set = set()
    for doc in (*primary, *extra):
        key = doc.get("id") or (doc.get("source"), doc.get("section"), (doc.get("content") or "")[:120])
        if key not in seen:
            seen.add(key)
            merged.append(doc)
        if len(merged) >= limit:
            break
    return merged
