# TrustRAG runtime architecture

```mermaid
flowchart TD
  files[Operator-approved files] --> parse[Loaders and chunking]
  parse --> encode[MPNet and BM25]
  encode --> index[(Qdrant)]
  encode --> manifest[Processed files and manifest]
  reviewer --> ui[Streamlit]
  ui --> api[FastAPI]
  api --> policy[Key and source policy]
  policy --> pipeline[execute_rag_pipeline]
  pipeline <--> store[(Chat and feedback)]
  pipeline --> guard[Guard and routing]
  guard --> retrieve[Scoped retrieval]
  index --> retrieve
  retrieve --> rank[FlashRank and evidence selection]
  rank --> generate[Answer and source IDs]
  guard --> gateway[LiteLLM SDK]
  generate --> gateway
  gateway --> groq[Groq]
  generate --> api
```

## Serving contract

1. A trusted operator runs [ingestion](app/ingestion/processor.py) offline. The loaders handle PDF, HTML, text and supported Office formats. A deterministic point key and manifest identify previously processed content. Keep input paths unique across the entire collection. A different embedding space requires rebuilding a separate index. The API has no public document upload route.
2. FastAPI validates request shape and length. In the [Compose profile](compose.yaml) a distinct API key maps to a subject through a SHA-256 fingerprint. That subject's sorted source grants and name determine the conversation owner. This avoids exposing old messages when grants change. The same subject with the same grants intentionally shares history. Never reuse a subject across users.
3. The stateless and streaming endpoints share [the Python pipeline](app/agents/pipeline.py). Policy refusals, unavailable guard service, casual conversation, missing evidence and generation have distinct paths. Only the chat API manages persistent turns. It checks thread ownership before streaming. Follow-up retrieval can use prior context. Incomplete turns must stay out of future model context.
4. A restricted search applies a source filter in Qdrant and checks source eligibility again in application code. The dense and sparse candidates compete for a finite pool. Default TinyBERT reranking, evidence selection and exact-match handling aim to recover relevant passages within that pool. Read the [retrieval contract](DOCS/RETRIEVAL_AND_SAFETY.md) for tradeoffs.
5. The model receives evidence and instructions through the in-process LiteLLM integration. The application maps inline numbers back to source cards and flags out-of-range references. A valid reference number cannot prove entailment. Stream consumers must handle error, interruption, refusal and abstention explicitly.

## Boundaries and persistence

| Component | Single-host profile | Important failure boundary |
|---|---|---|
| Streamlit | Separate non-root container, same network namespace as API | Key change clears UI identity. No provider key is required here. |
| API | One Uvicorn worker, peer-address quota | A shared proxy can concentrate quotas. Startup checks the model catalog on a best-effort basis. |
| Qdrant | Embedded index on persistent volume | Requires exclusive access. Authenticated mode refuses an unavailable configured remote endpoint. |
| Chat and feedback | SQLite or PostgreSQL via CHAT_DATABASE_URL | Contains raw user data. Scope access and backups. |
| Graph | SQLite or PostgreSQL via DATABASE_URL | Checkpointer still initialized by lifespan. Close it even if chat initialization fails. |
| Provider | Groq via LiteLLM SDK | External transfer, latency, rate limits and model availability. No separate proxy to deploy. |

[LangGraph](app/agents/graph.py) and its nodes remain an experimental workflow and optional diagram. Neither query endpoint uses that graph as its request executor. The graph and the live pipeline may diverge. Do not use graph diagrams as proof of serving behavior. Preview is off because rendering can use an external service.

See [release validation](FINAL_VALIDATION_REPORT.md), [known limits](KNOWN_LIMITATIONS.md) and [deployment operations](AWS_DEPLOYMENT_GUIDE.md).
