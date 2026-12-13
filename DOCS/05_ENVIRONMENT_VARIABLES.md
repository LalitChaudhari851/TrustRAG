# 🔑 Environment Variables & Configuration

The project loads environment variables in `app/config.py` and validates request payloads with Pydantic. For a new local installation, copy `.env.example` to `.env` and configure the providers and index.

---

## 🧠 LLMs

| Variable | Description | Example |
| :--- | :--- | :--- |
| `GROQ_API_KEY` | Primary key for Groq LLM calls (Planner + Responder nodes) | `gsk_...` |

---

## 🔀 LLM Gateway

| Variable | Description | Example |
| :--- | :--- | :--- |
| `GROQ_MODEL` | Generation model ID in the Groq catalog | `qwen/qwen3.8-27b` |
| `GUARDRAIL_MODEL` | Model for the separate Groq guard | `openai/gpt-oss-20b` |
| `GROQ_FALLBACK_MODELS` | Optional comma-separated list of up to two Groq model IDs | Empty by default |

---

## 🌐 Gemini Embeddings

| Variable | Description | Example |
| :--- | :--- | :--- |
| `GEMINI_API_KEY` | Google Gemini API key used to generate 3072-dim embeddings via `gemini-embedding-2-preview` | `AIza...` |

---

## 🗄️ Vector Database

| Variable | Description | Example |
| :--- | :--- | :--- |
| `QDRANT_API_KEY` | Qdrant Cloud access token | `xyz...` |
| `QDRANT_CLUSTER_ENDPOINT` | Full URL of your Qdrant Cloud cluster | `https://your-cluster.cloud.qdrant.io:6333` |

---

## 🕵️ Observability

| Variable | Description | Example |
| :--- | :--- | :--- |
| `LOGFIRE_TOKEN` | Pydantic Logfire token — traces every API call, parsing step, and retrieval span | `logfire_...` |
| `LANGSMITH_API_KEY` | LangSmith token — records LangGraph node transitions, prompts, and token usage | `lsv2_...` |
| `LANGSMITH_PROJECT` | LangSmith project name to group traces | `enterprise_rag` |
| `LANGSMITH_TRACING` | Enable/disable LangSmith tracing | `true` |
| `LANGSMITH_ENDPOINT` | LangSmith API endpoint | `https://api.smith.langchain.com` |

---

## 🧪 Evals

| Variable | Description | Example |
| :--- | :--- | :--- |
| `JUDGE_GROQ` | Separate Groq key used exclusively by the RAGAS eval pipeline as the judge LLM. Keeping it separate ensures eval runs cannot exhaust the production key. | `gsk_...` |

---

## 🖥️ Backend

| Variable | Description | Example |
| :--- | :--- | :--- |
| `BACKEND_URL` | URL the Streamlit UI uses to reach the FastAPI backend | `http://localhost:8000` |

---

## 🔒 Security Best Practices
1.  **Never** commit your `.env` file to Git — it is in `.gitignore`.
2.  Use `.env.example` as the template when onboarding new developers.
3.  Keep `JUDGE_GROQ` on a separate key so eval workloads cannot rate-limit the live app.


## Serving and evaluation settings

| Variable | Meaning |
|---|---|
| `AUTH_MODE`, `API_KEYS` | Local demo defaults to `none`. The container defaults to `apikey` and requires a nonempty allowlist. Supply one secret per identity. Unsupported modes fail startup. |
| `CORS_ORIGINS` | Explicit comma-separated browser origins. Include the HTTPS client origin when the browser calls FastAPI directly. |
| `EMBEDDING_BACKEND` | Pin `local` or `gemini` to the indexed encoder. `auto` retains local-demo fallback behavior. |
| `DENSE_EMBEDDING_MODEL` | Sentence Transformers model for the local backend. The reference index uses `all-mpnet-base-v2`. |
| `FLASHRANK_CACHE_DIR`, `BM25_MODEL_PATH` | Optional pre-provisioned reranker cache and FastEmbed BM25 snapshot directory for offline use. |
| `LANGSMITH_TRACING` | Defaults to `false`. Enable external tracing only for data cleared for that destination. |
| `FEEDBACK_DB_PATH` | Durable SQLite database for live chat history and feedback. `DATABASE_URL` configures the separate LangGraph checkpointer. |
