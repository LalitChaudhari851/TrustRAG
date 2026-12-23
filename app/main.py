# ============================================================
# CRITICAL: logfire MUST be configured before ALL other imports
# so that spans from all modules are captured from the start.
# ============================================================
import logfire
import os
from sqlite3 import OperationalError as SQLiteUnavailable
from psycopg import OperationalError as PostgresUnavailable
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
import sys
from dotenv import load_dotenv

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

load_dotenv()
logfire.configure(token=os.getenv("LOGFIRE_TOKEN"))

# Now safe to import app modules - logfire is already active
import uuid
from fastapi import FastAPI, Response, Request
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded
from slowapi import _rate_limit_exceeded_handler

from app.config import settings
from app.api.auth import get_current_user
from app.models.api_schemas import ChatStreamRequest
from app.guardrails import initialize_rails, guard
from app.services.retrieval.embedding import _init as init_embeddings
from app.agents.persistence import get_checkpointer, close_checkpointer
from app.models.feedback_db import get_connection, init_feedback_db
from app.api.ratelimit import limiter

from pydantic import Field
from fastapi import Header, HTTPException
from typing import Optional
from contextlib import asynccontextmanager, closing


def check_models_availability():
    warnings = []
    available = []
    try:
        from groq import Groq
        with Groq(api_key=settings.GROQ_API_KEY, timeout=5, max_retries=0) as client:
            available = [m.id for m in client.models.list().data]
        if settings.GROQ_MODEL not in available:
            msg = "Configured generation model unavailable."
            logfire.warning(f"⚠️ {msg}")
            warnings.append(msg)
        if settings.GUARDRAIL_MODEL not in available:
            msg = "Configured guard model unavailable."
            logfire.warning(f"⚠️ {msg}")
            warnings.append(msg)
    except Exception:
        msg = "Could not query the model catalog at startup."
        logfire.warning(f"⚠️ {msg}")
        warnings.append(msg)
    return {
        "available_models": available,
        "warnings": warnings,
    }


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Log guard configuration and validate models against provider
    CODE_DEFAULT_GUARD_MODE = "single_call"
    active_guard_mode = getattr(settings, "GUARD_MODE", "single_call")
    active_guard_model = getattr(settings, "GUARDRAIL_MODEL", "openai/gpt-oss-20b")
    logfire.info(
        f"🛡️ Startup Guardrail Config: GUARD_MODE='{active_guard_mode}', GUARDRAIL_MODEL='{active_guard_model}'"
    )
    if active_guard_mode != CODE_DEFAULT_GUARD_MODE:
        logfire.warning(
            f"⚠️ Active GUARD_MODE '{active_guard_mode}' differs from code default '{CODE_DEFAULT_GUARD_MODE}'"
        )
    if active_guard_mode not in {"single_call", "nemo", "combined"}:
        raise RuntimeError("Unsupported GUARD_MODE.")
    if settings.AUTH_MODE not in {"none", "apikey"}:
        raise RuntimeError("AUTH_MODE must be none or apikey.")
    if settings.AUTH_MODE == "apikey" and not settings.API_KEYS:
        raise RuntimeError("AUTH_MODE=apikey requires a nonempty API_KEYS allowlist.")
    if "*" in settings.CORS_ORIGINS:
        raise RuntimeError("Configure explicit CORS origins or disable cross-origin requests.")
    app.state.model_check = check_models_availability()
    if active_guard_mode in {"nemo", "combined"}:
        initialize_rails()
    init_embeddings()
    try:
        get_checkpointer()
        init_feedback_db()
        from app.models.documents import recover_interrupted
        recover_interrupted()
        yield
    finally:
        close_checkpointer()


# Initialize FastAPI with Lifespan
app = FastAPI(title="TrustRAG Enterprise API", lifespan=lifespan)


@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    # Pydantic's default errors can include raw prompts and request bodies.
    return JSONResponse(status_code=422, content={"detail": "Invalid request. Check field types and lengths."})


@app.exception_handler(SQLiteUnavailable)
@app.exception_handler(PostgresUnavailable)
async def chat_storage_unavailable(request, exc):
    logfire.error("Chat storage unavailable", error_type=type(exc).__name__)
    return JSONResponse(status_code=503, content={"detail": "Conversation storage temporarily unavailable."},
                        headers={"Retry-After": "3"})

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type", "X-API-Key", "X-Request-ID", "X-User-ID",
                   "X-Eval-Trace", "X-Reranker-Margin", "X-Reranker-Min-Score", "X-Candidate-Limit", "X-File-Name"],
)


@app.middleware("http")
async def add_request_id_and_logging(request: Request, call_next):
    try:
        request_id = str(uuid.UUID(request.headers.get("x-request-id", "")))
    except ValueError:
        request_id = str(uuid.uuid4())
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    response.headers.setdefault("Cache-Control", "no-store")
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


# Include v1 Modern Product API Routes
from app.api.routes.chat import router as chat_router
from app.api.routes.feedback import router as feedback_router
from app.api.routes.threads import router as threads_router
from app.api.routes.documents import router as documents_router

app.include_router(chat_router)
app.include_router(feedback_router)
app.include_router(threads_router)
app.include_router(documents_router)


class QueryRequest(ChatStreamRequest):
    return_trace: Optional[bool] = False
    reranker_margin: Optional[float] = Field(None, ge=0, le=1)
    reranker_min_score: Optional[float] = Field(None, ge=0, le=1)
    candidate_limit: Optional[int] = Field(None, ge=1, le=100)
    
    
@app.get("/")
def home():
    return {"message": "TrustRAG API is live."}


@app.get("/ready")
def ready():
    """Check local prerequisites without making a billable inference request."""
    from app.services.retrieval.qdrant_service import client
    from app.services.retrieval.embedding import get_embedding_dim
    try:
        collection = client.get_collection(settings.QDRANT_COLLECTION)
        vectors = collection.config.params.vectors
        dense = vectors.get("dense") if isinstance(vectors, dict) else vectors
        if not collection.points_count or not dense or dense.size != get_embedding_dim():
            raise ValueError("Index and embedding configuration mismatch.")
        if settings.HYBRID_SEARCH and "sparse" not in (collection.config.params.sparse_vectors or {}):
            raise ValueError("Hybrid search requires a sparse index.")
    except Exception as exc:
        raise HTTPException(503, "Knowledge index unavailable or incompatible.") from exc
    try:
        with closing(get_connection()) as conn:
            conn.execute("SELECT 1 FROM threads LIMIT 1").fetchone()
    except Exception:
        raise HTTPException(503, "Conversation storage unavailable.") from None
    return {"status": "ready"}


@app.get("/config")
def get_server_config(request: Request, response: Response):
    """Returns the live active runtime configuration for audit and eval verification."""
    from app.api import auth
    principal = get_current_user(request, response)
    from app.guardrails.single_call import get_active_guard_model
    model_check = getattr(app.state, "model_check", {}) if hasattr(app, "state") else {}
    return {
        "can_manage_documents": bool(auth.document_policy and principal in auth.document_policy.uploaders),
        "GROQ_MODEL": settings.GROQ_MODEL,
        "GUARD_MODE": settings.GUARD_MODE,
        "code_default_guard_mode": "single_call",
        "GUARDRAIL_MODEL": settings.GUARDRAIL_MODEL,
        "guard_model_used": get_active_guard_model(),
        "RETRIEVAL_MODE": settings.RETRIEVAL_MODE,
        "RERANKER_RELATIVE_MARGIN": settings.RERANKER_RELATIVE_MARGIN,
        "RERANKER_MIN_SCORE": settings.RERANKER_MIN_SCORE,
        "QUERY_REWRITE": settings.QUERY_REWRITE,
        "model_warnings": model_check.get("warnings", []),
    }


@app.get("/graph")
def get_graph_image(request: Request, response: Response):
    """
    Returns the Mermaid image of the agent's workflow.
    """
    get_current_user(request, response)
    if not settings.ENABLE_GRAPH_PREVIEW:
        raise HTTPException(404, "Graph preview disabled.")
    from app.agents.graph import rag_agent
    try:
        png_bytes = rag_agent.get_graph().draw_mermaid_png()
        return Response(content=png_bytes, media_type="image/png")
    except Exception as e:
        raise HTTPException(503, "Workflow diagram unavailable.") from e
    
    
from app.agents.pipeline import GuardUnavailable, execute_rag_pipeline


@app.post("/query")
@limiter.limit(settings.RATE_LIMIT_PER_MINUTE)
def query(
    payload: QueryRequest, request: Request, response: Response,
    x_reranker_margin: Optional[float] = Header(None, ge=0, le=1),
    x_reranker_min_score: Optional[float] = Header(None, ge=0, le=1),
    x_candidate_limit: Optional[int] = Header(None, ge=1, le=100),
):
    """Run one stateless question against the shared corpus."""
    user_id = get_current_user(request, response)
    q = payload.q
    thread_id = payload.thread_id or str(uuid.uuid4())
    trace_req = settings.ENABLE_EVAL_TRACE and (
        payload.return_trace or request.headers.get("x-eval-trace", "").lower() == "true")
    try:
        result = execute_rag_pipeline(
            q=q,
            thread_id=thread_id,
            user_id=user_id,
            retrieval_mode=payload.retrieval_mode,
            stream=False,
            guard_fn=guard,
            return_trace=trace_req,
            reranker_margin=payload.reranker_margin if payload.reranker_margin is not None else x_reranker_margin,
            reranker_min_score=payload.reranker_min_score if payload.reranker_min_score is not None else x_reranker_min_score,
            candidate_limit=payload.candidate_limit if payload.candidate_limit is not None else x_candidate_limit,
        )
        logfire.info("Query finished", outcome=result["outcome"])
        response.headers["Cache-Control"] = "no-store"
        return result
    except GuardUnavailable:
        logfire.error("Safety service unavailable")
        raise HTTPException(503, detail={"code": "guard_unavailable", "retryable": True}) from None
    except Exception as e:
        logfire.error("Question processing failed", error_type=type(e).__name__)
        raise HTTPException(503, "Question processing is temporarily unavailable.") from e
