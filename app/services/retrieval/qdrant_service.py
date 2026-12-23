import os
import time
import logfire
from qdrant_client import QdrantClient
from qdrant_client.http import models
from app.config import settings
from app.services.retrieval.embedding import embed_query, embed_sparse_query

LOCAL_QDRANT_PATH = "data/local_qdrant"


def _init_local_client(target_path: str = LOCAL_QDRANT_PATH) -> QdrantClient:
    """
    Initializes a local embedded Qdrant client and ensures the collection metadata
    is properly recognized even after service restarts.
    """
    qc = QdrantClient(path=target_path)
    collection_name = getattr(settings, "QDRANT_COLLECTION", "enterprise_rag_v2")
    try:
        if not qc.collection_exists(collection_name):
            col_dir = os.path.join(target_path, "collection", collection_name)
            if os.path.exists(col_dir):
                logfire.info(f"Re-registering local collection '{collection_name}' in metadata...")
                qc.create_collection(
                    collection_name=collection_name,
                    vectors_config={
                        "dense": models.VectorParams(
                            size=768,
                            distance=models.Distance.COSINE,
                        )
                    },
                    sparse_vectors_config={
                        "sparse": models.SparseVectorParams(
                            modifier=models.Modifier.IDF
                        )
                    },
                )
    except Exception as e:
        logfire.warning("Local collection metadata unavailable", error_type=type(e).__name__)
    return qc


def get_qdrant_client() -> QdrantClient:
    """
    Initializes Qdrant client with automatic failover to local embedded storage
    if the remote cluster is unreachable or unconfigured.
    """
    url = getattr(settings, "QDRANT_URL", None)
    api_key = getattr(settings, "QDRANT_API_KEY", None)

    if url == ":memory:":
        return QdrantClient(":memory:")

    if not url or url.lower() in ("local", ":memory:", "none") or os.path.exists(url):
        target = url if (url and os.path.exists(url)) else LOCAL_QDRANT_PATH
        logfire.info("Using local embedded Qdrant storage")
        return _init_local_client(target)

    try:
        remote_client = QdrantClient(url=url, api_key=api_key, timeout=3.0)
        remote_client.get_collections()
        logfire.info("Connected to remote Qdrant cluster")
        return remote_client
    except Exception as e:
        if settings.AUTH_MODE != "none":
            raise RuntimeError("Configured Qdrant service unavailable.") from e
        logfire.warning(
            "Remote Qdrant unreachable, using local embedded storage", error_type=type(e).__name__
        )
        return _init_local_client(LOCAL_QDRANT_PATH)


# Initialize Qdrant Client (with automatic resilient fallback)
client = get_qdrant_client()


def compute_python_rrf(dense_ranks: list[str], sparse_ranks: list[str], k: int = 60) -> list[tuple[str, float]]:
    """
    Plain-Python Reciprocal Rank Fusion (RRF) implementation.
    Kept strictly for unit testing and offline verification.
    """
    scores: dict[str, float] = {}
    for rank, doc_id in enumerate(dense_ranks):
        scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank + 1)
    for rank, doc_id in enumerate(sparse_ranks):
        scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank + 1)
    return sorted(scores.items(), key=lambda x: x[1], reverse=True)


def search_enterprise_knowledge(
    query: str,
    limit: int = 15,
    hybrid: bool | None = None,
    query_filter: models.Filter | None = None
) -> list[dict]:
    """
    Performs high-precision vector search in the enterprise knowledge base.
    Uses Qdrant native hybrid (Prefetch + FusionQuery(RRF)) when hybrid is enabled,
    or named dense vector search when hybrid is disabled.
    
    Returns a list of dicts containing chunk content and rich document metadata.
    """
    use_hybrid = settings.HYBRID_SEARCH if hybrid is None else hybrid
    # Unscoped callers (including shared mode) cannot see private uploads.
    if query_filter is None:
        from app.api.document_access import managed_marker
        query_filter = models.Filter(must_not=[managed_marker()])
    collection = settings.QDRANT_COLLECTION

    t_embed_start = time.perf_counter()
    dense_vector = embed_query(query)
    sparse_vector = None
    if use_hybrid:
        try:
            sparse_vector = embed_sparse_query(query)
        except Exception as e:
            if hybrid is True or settings.AUTH_MODE != "none":
                raise RuntimeError("Sparse embedding unavailable.") from e
            logfire.warning("Sparse embedding unavailable, using dense search", error_type=type(e).__name__)
            use_hybrid = False
    embed_latency_ms = (time.perf_counter() - t_embed_start) * 1000.0

    t_qdrant_start = time.perf_counter()
    try:
        if use_hybrid and sparse_vector is not None:
            logfire.info(f"🔎 Executing Qdrant Native Hybrid Search (Dense + Sparse RRF) on '{collection}' (filter={bool(query_filter)})")
            response = client.query_points(
                collection_name=collection,
                prefetch=[
                    models.Prefetch(query=dense_vector, using="dense", limit=limit, filter=query_filter),
                    models.Prefetch(query=sparse_vector, using="sparse", limit=limit, filter=query_filter),
                ],
                query=models.FusionQuery(fusion=models.Fusion.RRF),
                query_filter=query_filter,
                limit=limit,
                with_payload=True,
            )
        else:
            logfire.info(f"🔎 Executing Qdrant Dense-Only Search on '{collection}' (filter={bool(query_filter)})")
            try:
                # Named dense vector in enterprise_rag_v2
                response = client.query_points(
                    collection_name=collection,
                    query=dense_vector,
                    using="dense",
                    limit=limit,
                    query_filter=query_filter,
                    with_payload=True,
                )
            except Exception as named_err:
                # Fallback for collections with unnamed single vector (e.g. legacy enterprise_rag)
                logfire.info("Named vector unavailable, trying unnamed vector", error_type=type(named_err).__name__)
                response = client.query_points(
                    collection_name=collection,
                    query=dense_vector,
                    limit=limit,
                    query_filter=query_filter,
                    with_payload=True,
                )

        qdrant_latency_ms = (time.perf_counter() - t_qdrant_start) * 1000.0

        results = []
        for res in response.points:
            payload = res.payload or {}
            results.append({
                "id": str(res.id),
                "content": payload.get("text", ""),
                "source": payload.get("source", "Unknown"),
                "source_type": payload.get("source_type", ""),
                "page": payload.get("page"),
                "total_pages": payload.get("total_pages"),
                "slide": payload.get("slide"),
                "slide_title": payload.get("slide_title"),
                "section": payload.get("section"),
                "chunk_index": payload.get("chunk_index"),
                "score": res.score,
                "latency_stage": {
                    "embed_ms": embed_latency_ms,
                    "qdrant_ms": qdrant_latency_ms,
                }
            })

        logfire.info(
            f"✅ Qdrant search returned {len(results)} points "
            f"(embed: {embed_latency_ms:.1f}ms, qdrant: {qdrant_latency_ms:.1f}ms)"
        )
        return results

    except Exception as e:
        logfire.error("Qdrant search failed", error_type=type(e).__name__)
        # A failed search must not be reported as evidence that the answer is absent.
        raise RuntimeError("Knowledge index query failed.") from e
