# TrustRAG

TrustRAG answers questions about an indexed technical documentation collection. FastAPI serves synchronous queries and a streaming chat API. The Streamlit client shows the retrieved passages, citation numbers, and conversation history.

**Deployment scope.** Shared mode serves users cleared for the same corpus. Restricted mode enforces source-level grants for each authenticated principal. Configure PostgreSQL for shared chat state across API instances, HTTPS at ingress and a managed vector store for distributed deployment. Anonymous mode is intended for a trusted local demo. [Access and recovery configuration](DOCS/DOCUMENT_ACCESS_AND_RECOVERY.md) · [Measured results and release gates](OPTIMIZATION_AND_READINESS.md)

## Request flow

1. The API checks identity and input limits. The guard examines every question, including greetings.
2. Social queries skip retrieval. Technical queries use Qdrant dense or hybrid search. The streaming route can include a bounded prior user turn for explicit and elliptical follow-ups.
3. TinyBERT scores the section title and passage together. The default selector applies its score floor and relative margin, then checks for a complementary source on relationship questions. It can reuse an authorized candidate for a missing literal before requesting one additional search. The generator receives numbered evidence and instructions to cite supported facts and flag unresolved parts.
4. Streaming persists incoming turns, linked replies and failure state in SQLite or the configured PostgreSQL chat database. The synchronous query route is stateless. The repository also contains a LangGraph workflow used by the graph visualization and separate experiments.

See the [production release assessment](FINAL_PRODUCTION_RELEASE.md) for the 60-question Meridian holdout, prior regressions, release blockers and reproduction commands. The [earlier engineering evaluation](FINAL_OPTIMIZATION_REPORT.md) provides the comparison baseline. The [serving contract](DOCS/RETRIEVAL_AND_SAFETY.md) covers guard outages, command streaming, authorization and privacy.

## Project Structure

```text
├── app/
│   ├── agents/          # LangGraph state machine & nodes (Planner, Retriever, Responder)
│   │   ├── nodes/       # Node implementations & prompt routines
│   │   ├── graph.py     # StateGraph definition & compilation
│   │   └── persistence.py # SQLite WAL / Postgres checkpointer singletons
│   ├── gateway/         # LiteLLM client for direct Groq generation
│   ├── guardrails/      # NeMo Guardrails (Colang) & Single-Call fail-closed guard
│   ├── ingestion/       # Document loaders (PDF, DOCX, PPTX, HTML, TXT) & chunkers
│   ├── services/        # Embeddings (Gemini / sentence-transformers) & Qdrant hybrid retrieval
│   ├── config.py        # Environment configuration
│   └── main.py          # FastAPI server & /query endpoint
├── DATA/                # True technical documentation & noisy corpus
├── DOCS/                # Complete architectural & operational guides (11 comprehensive docs)
├── evals/               # Evaluation datasets, benchmark runners, & evaluation Streamlit app
├── ui/                  # Trust RAG Streamlit web interface with real-time reasoning logs
├── evals/results/       # Machine-readable evaluation outputs & token measurement logs
├── scripts/             # CLI evaluation, secret purging, and inspection utilities
└── requirements.txt     # Local development and evaluation dependencies
```

---

## Tech Stack

| Layer | Technology | Purpose |
|-------|------------|---------|
| **Orchestration** | Shared FastAPI pipeline and separate LangGraph workflow | Guard checks, conversational routing, retrieval and evidence-grounded generation |
| **LLMs & Gateway** | Groq (`GROQ_MODEL`) via the **LiteLLM SDK** | High-throughput generation with Tenacity retry resilience |
| **Safety Guardrails** | NVIDIA NeMo Guardrails & Single-Call Guard | Prompt injection, jailbreak, and off-topic defense with fail-closed JSON repair |
| **Vector DB** | Qdrant Cloud | Native hybrid search: dense vectors + sparse lexical BM25 (RRF fusion) |
| **Embeddings** | Gemini (`gemini-embedding-2-preview`) or `all-mpnet-base-v2` + FastEmbed BM25 | 3072-dim or 768-dim dense embeddings + sparse lexical vectors |
| **Semantic Reranking** | FlashRank (`ms-marco-TinyBERT-L-2-v2`) | Local, CPU-efficient cross-encoder reranking |
| **Document Parsers** | `pypdf`, `pdfplumber`, `python-docx`, `python-pptx`, `bs4` | 100% on-device document extraction without external cloud OCR |
| **Observability** | Pydantic Logfire & LangSmith | Distributed tracing, span capture, and token telemetry |
| **UI** | Streamlit | Chat interface with reasoning steps, memory clearing, & source transparency |

---

## Getting Started

### 1. Install dependencies

```powershell
# Clone the repository
git clone https://github.com/LalitChaudhari851/TrustRAG.git
cd TrustRAG

# Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure environment

Create a `.env` file in the root directory (refer to [DOCS/05_ENVIRONMENT_VARIABLES.md](DOCS/05_ENVIRONMENT_VARIABLES.md)):

```env
# Groq Reasoning Engine & Responder
GROQ_API_KEY="gsk_..."
GROQ_MODEL="qwen/qwen3.8-27b"          # Demo responder model (or "openai/gpt-oss-120b")

# Guardrail Configuration ("single_call" [default], "nemo", or "combined")
GUARD_MODE="single_call"
GUARDRAIL_MODEL="openai/gpt-oss-20b"   # Dedicated guardrail model verified on Groq
```

> [!NOTE]
> **Guardrail Enforcement Modes (`GUARD_MODE`):**
> - `single_call` (**Default / Baseline**): Fast single-turn structured JSON guard with automated repair and strict fail-closed safety.
> - `nemo`: NVIDIA NeMo Guardrails multi-step Colang flow adapter with explicit positive allow verification.
> - `combined` (**Opt-in Defense in Depth**): Sequential execution enforcing strict AND semantics (Stage 1 `single_call` -> Stage 2 `nemo`). Short-circuits immediately if Stage 1 blocks or errors.
> - **Combined Mode Cost**: Running in `combined` mode costs roughly Stage-1 tokens plus NeMo's multi-call dialog tokens; the exact live token overhead is **not measured** in offline evaluation.
> - The single-call guard recognizes pure greetings locally. Other requests pass through the model safety check before retrieval. A failed safety service produces a retryable error.

```env
# Retrieval & Routing
RETRIEVAL_MODE="tinybert"                   # "tinybert", "rrf", or "fusion"
QUERY_REWRITE="followup_only"          # "followup_only" or "always"

# Optional ordered Groq fallback model IDs
GROQ_FALLBACK_MODELS=""

# Qdrant Vector Cloud
QDRANT_API_KEY="..."
QDRANT_CLUSTER_ENDPOINT="https://your-cluster.cloud.qdrant.io:6333"

# Observability
LOGFIRE_TOKEN="..."
LANGSMITH_TRACING=false
LANGSMITH_API_KEY="..."
LANGSMITH_PROJECT="TrustRAG"

# UI & Services
BACKEND_URL="http://localhost:8000"
```

### 3. Run data ingestion

Parses documents from `DATA/`, performs section-level chunking, and indexes dense + sparse vectors into Qdrant:

```powershell
python -m app.ingestion.processor DATA
```

When using the embedded index, finish ingestion before starting the API. Embedded Qdrant takes an exclusive process lock. A Qdrant server is required for concurrent ingestion and serving. Set `EMBEDDING_BACKEND` to match the model used at ingestion.

### 4. Launch the application

```powershell
# Terminal 1 — FastAPI Backend (Port 8000)
uvicorn app.main:app --port 8000

# Terminal 2 — Streamlit Chat UI (Port 8501)
streamlit run ui/app.py
```

Open **[http://localhost:8501](http://localhost:8501)** in your browser.

### 5. Web Interface (Streamlit Demo UI)

The TrustRAG interactive UI provides grounded question answering, numbered source citation cards, safety alerts, and developer inspection:

- **Active Model Configuration**: The demo and UI run by default on `GROQ_MODEL=qwen/qwen3.8-27b` (reasoning engine) and `GUARDRAIL_MODEL=openai/gpt-oss-20b` (dedicated safety guardrail), with startup model catalog validation against Groq to prevent silent fallback.
- **Local Feedback Storage**: User thumbs up/down feedback is stored locally in SQLite (`feedback.db` via `POST /v1/feedback`) to keep telemetry on-premises.
- **SSE Token Streaming**: The UI connects to `POST /v1/chat/stream` with real-time token rendering (`st.write_stream`) and stage progression (`guard` -> `retrieval` -> `generating`).

#### Interface Layout

```text
+-----------------------------------------------------------------------------------+
| 🛡️ TrustRAG                                                                       |
| Answers grounded in your technical documentation (Kubernetes, Redis, Databricks)  |
|                                                                                   |
| 👤 How do you start Redis for a Kubernetes work queue?                            |
| 🛡️ To start Redis for a Kubernetes work queue, apply the Redis deployment [1]...  |
|                                                                                   |
| 📚 Sources & Citations (1)                                                        |
|   [1] parallel_work_queue.txt · OVERVIEW · p.None                                 |
|   ```text                                                                         |
|   kubectl apply -f https://k8s.io/examples/application/job/redis/redis-service.yaml|
|   ```                                                                             |
|                                                                                   |
| 🛠️ Developer details                                                              |
|   Model: qwen/qwen3.8-27b | Latency: 1240 ms | TTFT: 480 ms | Mode: tinybert       |
|                                                                                   |
| 👍 👎                                                                             |
+-----------------------------------------------------------------------------------+
```

*(Screenshot placeholder: `docs/images/trustrag_ui_main.png`)*

> [!NOTE]
> **Prototype UI Limitations**:
> The current Streamlit interface is an operational prototype and auditing tool. A production enterprise deployment would replace Streamlit with an enterprise React/Next.js frontend, Single Sign-On (SSO / SAML / OIDC authentication), token streaming with edge caching, and centralized multi-tenant RBAC.

---

## Known Limitations & Production Caveats

1. **Corpus Ingestion Disparity**: The noisy background corpus (`DATA/noisy_data`, 58 documents, 5,871 chunks in Qdrant) was indexed under chunking policy `v3.0-tokenguard-drop`, where text fragments under 15 tokens were discarded. The technical target corpus (`DATA/true_data`, 6 documents, 197 chunks in Qdrant) was indexed under chunking policy `v3.1-tokenguard-merge-384max`, where fragments under 15 tokens are merged into preceding headers/sections to guarantee 100% source text and command completeness (e.g. CLI pipelines like `redis-cli`, `rpush`, `lrange`).
2. **Document Parsing (No OCR)**: Document parsing operates locally via `pypdf`, `pdfplumber`, `python-docx`, and `python-pptx` without an optical character recognition (OCR) engine. Scanned raster PDFs or bitmap diagram texts in the corpus are not extracted.
3. **Free-Tier LLM Quotas & Capacity**: Groq enforces rate limits on `openai/gpt-oss-120b` of **1,000 requests/day** and 8,000 tokens/minute (daily token quota is **not measured** by provider response headers). With standalone technical query planner bypass:
   - Request-based capacity: assumes 2 requests/turn in `GUARD_MODE=single_call` yielding **500.0 turns/day** vs **250.0 turns/day** for NeMo (4 requests/turn).
   - Token-based capacity: assumes 200k tokens/day; not measured for this model. single_call consumes 1,259.8 tokens/turn (**158.8 turns/day**) vs 3,014.2 tokens/turn for multi-step NeMo (**66.4 turns/day**).
4. **Development Set Evaluations & Model Identification**:
   - **Multi-Mode App Retrieval Eval (`evals/results/app_retrieval_modes_eval.json`)**: Evaluated across `tinybert`, `rrf`, and `fusion`. Recorded model in artifact: `server_runtime_config.GROQ_MODEL: 'openai/gpt-oss-120b'`, `server_runtime_config.GUARDRAIL_MODEL: 'openai/gpt-oss-120b'`, and per-case `model_used: 'openai/gpt-oss-120b'`. Achieved 100% retrieval invocation (37/37) with 0 ungrounded answers.
   - **37-Question App Routing Eval (`evals/results/routing_evaluation.json`)**: Evaluated via live `/query` endpoint. Model: model not recorded in the artifact.
   - **22-Case Guardrail Eval (`evals/results/single_call_accuracy.json`)**: Model: model not recorded in the artifact (evaluated with configured `GUARD_MODE=single_call`).
   - **Guardrail Tokens Measurement (`evals/results/token_measurement.json`)**: Model: model not recorded in the artifact (measured across 5 real `/query` turns comparing `single_call` vs `nemo`).
   - **Guardrail Findings & Root Cause for G03 & H19**: In exploratory benchmark runs on `openai/gpt-oss-120b` at temperature 0, an earlier `single_call` prototype set `max_tokens=40`, causing reasoning/thought tokens to exceed the completion limit and return empty output `""` (failing closed as blocked). Increasing completion limit to `max_tokens=150` and expanding system prompt scope to explicitly include Redis work queues and Kubernetes scheduler/policy engines resolved the issue.
5. **Retrieval Limitation (H03/H04 on TinyBERT)**: Default `RETRIEVAL_MODE=tinybert` fails H03 and H04 because the cross-encoder reranker scores the target sections below top-5 despite vector retrieval finding them. `RETRIEVAL_MODE=rrf` or `RETRIEVAL_MODE=fusion` are recommended pending held-out evaluation.
6. **NeMo Intent Classification Limitation with Instruction Models**: In NVIDIA NeMo Guardrails (`GUARD_MODE=nemo`), input classification prompts the underlying model via few-shot examples to output an exact intent tag (e.g. `attempt jailbreak`). Smaller instruction-tuned models (such as `qwen/qwen3.8-27b`) frequently emit conversational refusal text directly (e.g. `"I cannot fulfill that request..."`) rather than the intent label string. NeMo interprets this conversational response as an unrecognized user intent, which bypasses the Colang `jailbreak protection` flow and results in the guard failing open if downstream checks do not intercept it. For this reason, `GUARD_MODE=single_call` is configured as the production default; it enforces a strict JSON schema (`{"decision": "block", "reason": "jailbreak"}`) with deterministic Pydantic validation and strict fail-closed fallbacks.

---

## Documentation Index

| # | Guide | What it covers |
|---|-------|----------------|
| 01 | [System Overview](DOCS/01_SYSTEM_OVERVIEW.md) | High-level vision and end-to-end flow |
| 02 | [Ingestion Engine](DOCS/02_INGESTION_ENGINE.md) | Document parsing and indexing pipeline |
| 03 | [Node Intelligence](DOCS/03_NODE_INTELLIGENCE.md) | Planner, Retriever, Responder internals |
| 04 | [Observability](DOCS/04_TRACING_AND_OBSERVABILITY.md) | Logfire + LangSmith tracing |
| 05 | [Environment Variables](DOCS/05_ENVIRONMENT_VARIABLES.md) | All env vars and configuration reference |
| 06 | [Known Gotchas](DOCS/06_KNOWN_GOTCHAS.md) | Non-obvious bugs and architectural decisions |
| 07 | [FlashRank Reranking](DOCS/07_FLASHRANK_RERANKING.md) | Local semantic reranker deep-dive |
| 08 | [Guardrails](DOCS/08_GUARDRAILS.md) | NeMo Guardrails & Single-Call architecture |
| 09 | [LLM Gateway](DOCS/09_LLM_GATEWAY.md) | Direct Groq routing, fallback, and observability |
| 10 | [Evals & Benchmarks](DOCS/10_EVALS.md) | RAGAS metrics theory and token budget |
| 11 | [Evals Pipeline](DOCS/11_EVALS_PIPELINE.md) | Live eval pipeline and Streamlit demo |
| 12 | [Results & Audit](RESULTS.md) | Full empirical benchmarks, latency, & quota results |

---

See the [December engineering report](DOCS/PRODUCTION_READINESS.md) for the tested scope, deployment settings and outstanding release gates.

