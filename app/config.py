import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Keep prompts, passages and responses out of tracing by default.
for prefix in ("LANGSMITH", "LANGCHAIN"):
    for field in ("INPUTS", "OUTPUTS"):
        os.environ.setdefault(f"{prefix}_HIDE_{field}", "true")

def _timeout(name, default):
    value = float(os.getenv(name, default))
    if not 0 < value <= 120:
        raise ValueError(f"{name} must be between 0 (exclusive) and 120 seconds")
    return value


class Settings:
    # --- GEMINI EMBEDDINGS ---
    EMBEDDING_BACKEND = os.getenv("EMBEDDING_BACKEND", "auto").lower()
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

    # --- VECTOR DB (QDRANT) ---
    QDRANT_URL = os.getenv("QDRANT_CLUSTER_ENDPOINT")
    QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")
    QDRANT_COLLECTION = os.getenv("QDRANT_COLLECTION", "enterprise_rag_v2")
    DENSE_EMBEDDING_MODEL = os.getenv("DENSE_EMBEDDING_MODEL", "all-mpnet-base-v2")
    HYBRID_SEARCH = os.getenv("HYBRID_SEARCH", "true").lower() == "true"
    RERANKER_MIN_SCORE = float(os.getenv("RERANKER_MIN_SCORE", "0.08"))
    RERANKER_RELATIVE_MARGIN = float(os.getenv("RERANKER_RELATIVE_MARGIN", "0.20"))
    PROJECT_UUID_NAMESPACE = os.getenv("PROJECT_UUID_NAMESPACE", "e38b3687-9418-4b7d-b6a4-22b6478d1326")

    # --- REASONING ENGINE (GROQ) ---
    GROQ_API_KEY = os.getenv("GROQ_API_KEY")
    GROQ_MODEL = os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b")
    GUARDRAIL_MODEL = os.getenv("GUARDRAIL_MODEL", "openai/gpt-oss-20b")
    GUARD_MODE = os.getenv("GUARD_MODE", "single_call").lower()  # single_call | nemo
    QUERY_REWRITE = os.getenv("QUERY_REWRITE", "followup_only").lower()  # followup_only | always | off
    RETRIEVAL_MODE = os.getenv("RETRIEVAL_MODE", "tinybert").lower()  # tinybert | rrf | fusion


    GROQ_FALLBACK_MODELS = os.getenv("GROQ_FALLBACK_MODELS", "")

    # --- OBSERVABILITY ---
    LANGSMITH_TRACING = os.getenv("LANGSMITH_TRACING", "false")
    LANGSMITH_API_KEY = os.getenv("LANGSMITH_API_KEY")
    LANGSMITH_PROJECT = os.getenv("LANGSMITH_PROJECT", "rag_scale_test")
    LANGSMITH_ENDPOINT = os.getenv("LANGSMITH_ENDPOINT", "https://api.smith.langchain.com")

    # --- PERSISTENCE & CHECKPOINTING ---
    DATABASE_URL = os.getenv("DATABASE_URL")
    SQLITE_DB_PATH = os.getenv("SQLITE_DB_PATH", "checkpoints.db")

    # --- GATEWAY RESILIENCE (TENACITY) ---
    LLM_MAX_RETRIES = int(os.getenv("LLM_MAX_RETRIES", "3"))
    LLM_RETRY_MIN_WAIT = float(os.getenv("LLM_RETRY_MIN_WAIT", "2.0"))
    LLM_RETRY_MAX_WAIT = float(os.getenv("LLM_RETRY_MAX_WAIT", "10.0"))
    PROVIDER_TIMEOUT_SECONDS = _timeout("PROVIDER_TIMEOUT_SECONDS", "12")
    GUARD_TIMEOUT_SECONDS = _timeout("GUARD_TIMEOUT_SECONDS", "6")
    ENABLE_EVAL_TRACE = os.getenv("ENABLE_EVAL_TRACE", "false").lower() == "true"
    ENABLE_GRAPH_PREVIEW = os.getenv("ENABLE_GRAPH_PREVIEW", "false").lower() == "true"
    RATE_LIMIT_STORAGE_URI = os.getenv("RATE_LIMIT_STORAGE_URI") or None

    # --- PRODUCT & API LAYER ---
    AUTH_MODE = os.getenv("AUTH_MODE", "none").lower()  # none (local demo) | apikey
    API_KEYS = [k.strip() for k in os.getenv("API_KEYS", "").split(",") if k.strip()]
    DOCUMENT_ACCESS_MODE = os.getenv("DOCUMENT_ACCESS_MODE", "shared").lower()
    DOCUMENT_POLICY_FILE = os.getenv("DOCUMENT_POLICY_FILE", "")
    CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",") if o.strip()]
    FEEDBACK_DB_PATH = os.getenv("FEEDBACK_DB_PATH", "feedback.db")
    CHAT_DATABASE_URL = os.getenv("CHAT_DATABASE_URL", "")
    RATE_LIMIT_PER_MINUTE = os.getenv("RATE_LIMIT_PER_MINUTE", "60/minute")

# Apply LangChain environment variables for automatic tracing
os.environ["LANGCHAIN_TRACING_V2"] = os.getenv("LANGSMITH_TRACING", "false")
os.environ["LANGCHAIN_API_KEY"] = os.getenv("LANGSMITH_API_KEY", "")
os.environ["LANGCHAIN_PROJECT"] = os.getenv("LANGSMITH_PROJECT", "rag_scale_test")
os.environ["LANGCHAIN_ENDPOINT"] = os.getenv("LANGSMITH_ENDPOINT", "https://api.smith.langchain.com")

settings = Settings()

