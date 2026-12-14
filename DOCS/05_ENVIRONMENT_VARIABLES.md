# Configuration for v1.0 review

Start with the [private demo](../README.md#run-a-private-demo). Compose reads **only the API service env file** for application secrets. Explicit service settings in [compose.yaml](../compose.yaml) override that file. Do not copy the full local template into the container. Never publish rendered Compose configuration. The UI receives the backend location and authentication mode.

| Variable | Meaning |
|---|---|
| AUTH_MODE, API_KEYS | Use apikey with distinct comma-separated high-entropy keys. Bare source defaults to none and trusts caller identity hints. Use that mode only in isolated tests. |
| DOCUMENT_ACCESS_MODE, DOCUMENT_POLICY_FILE | Use restricted and a readable JSON file. The source default shared allows all authenticated users to read the collection. |
| GROQ_API_KEY, GROQ_MODEL, GUARDRAIL_MODEL | API-only secret and model IDs. Check actual availability in /config and run a real canary. |
| GUARD_MODE, GROQ_FALLBACK_MODELS | Default single_call. Optional nemo or combined. Up to two fallback model IDs. Verify provider access first. |
| PROVIDER_TIMEOUT_SECONDS, GUARD_TIMEOUT_SECONDS | 12 and 6 by default. Retry settings LLM_MAX_RETRIES, LLM_RETRY_MIN_WAIT and LLM_RETRY_MAX_WAIT affect gateway retries. These budgets do not bound all end-to-end work. |
| EMBEDDING_BACKEND, DENSE_EMBEDDING_MODEL | Prefer local with all-mpnet-base-v2. auto may select Gemini if GEMINI_API_KEY is present. Keep ingestion and serving aligned. |
| QDRANT_CLUSTER_ENDPOINT, QDRANT_COLLECTION, QDRANT_API_KEY | local, an existing directory, :memory: for tests, or a verified private HTTPS URL. API key for remote access. |
| HYBRID_SEARCH, RETRIEVAL_MODE, QUERY_REWRITE | true, tinybert, followup_only in the default profile. Keep index and sparse settings compatible. |
| RERANKER_MIN_SCORE, RERANKER_RELATIVE_MARGIN | Default 0.08 and 0.20. Keep historical runs tied to their recorded values. |
| PROCESSED_DATA_DIR, PROJECT_UUID_NAMESPACE | Writable processed data and manifest location, stable point-ID namespace. Changing the namespace requires index reconciliation. |
| HF_HOME, BM25_MODEL_PATH, FLASHRANK_CACHE_DIR | Model cache, optional local BM25 snapshot path and ranker cache. Ingestion also resolves the MPNet tokenizer by its Hugging Face ID. Pre-stage it for offline use. |
| FEEDBACK_DB_PATH, CHAT_DATABASE_URL | SQLite file or PostgreSQL connection for chat and feedback. |
| SQLITE_DB_PATH, DATABASE_URL | Separate graph checkpoint settings. Readiness checks the chat store and index. |
| RATE_LIMIT_PER_MINUTE, RATE_LIMIT_STORAGE_URI | Default 60/minute on limited endpoints by peer IP, local memory. A shared store requires an installed driver. |
| BACKEND_URL, CORS_ORIGINS | Loopback HTTP or trusted HTTPS for UI calls. Empty browser origin allowlist in Compose. Explicit comma-separated origins only. |
| ENABLE_EVAL_TRACE, ENABLE_GRAPH_PREVIEW | Keep false. Trace can return passages. Diagram rendering can contact a third party. |
| LOGFIRE_SEND_TO_LOGFIRE, LANGSMITH_TRACING | Keep false. Leave LOGFIRE_TOKEN and LANGSMITH_API_KEY unset. Review any exporter, endpoint and redaction configuration before activation. |
| JUDGE_GROQ | Historical evaluation only. |

## Policy format

```json
{"keys":{"<lowercase SHA-256 hex of reviewer key>":"reviewer"},"subjects":{"reviewer":["guide.txt"]}}
```

Use exact relative source paths, including case and forward slashes. Ensure one stable subject per person. Empty grants deny access. Rotate an exposed key by replacing both the accepted secret and the fingerprint, then recreate the services. Verify that the retired key fails. If a subject or its grants change, its old transcript remains stored under a different owner. Do not reassign old subjects.

## Local Python development

Use [the development dependencies](../README.md#development-and-review). In an isolated directory with no existing secrets, copy the [template](../.env.example) to .env and populate the two keys and an absolute policy path. The private demo helper creates a matching policy and documents. Set these variables before importing the app. The source process reads .env on startup. Keep the backend environment private. Launch the UI from an isolated environment without provider credentials where possible.

```sh
python -m app.ingestion.processor deploy/private/docs demo
python -m uvicorn app.main:app --host 127.0.0.1 --port 8080 --no-proxy-headers
# Second terminal
python -m streamlit run ui/app.py --server.address 127.0.0.1
```
