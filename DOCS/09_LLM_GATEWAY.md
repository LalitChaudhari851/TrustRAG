# Direct Groq generation with LiteLLM

TrustRAG runs the LiteLLM Python SDK inside its API process. The planner and both answer routes send chat completions to Groq over HTTPS. The guard keeps its existing Groq client and independently validates its decision before retrieval or generation.

## Configuration

| Setting | Purpose |
|---|---|
| `GROQ_API_KEY` | Supply a Groq key at runtime using the deployment secret store or a local ignored `.env`. The same credential serves generation and the guard. |
| `GROQ_MODEL` | Bare Groq model ID, including its publisher namespace when present. The default is `qwen/qwen3.8-27b`. |
| `GUARDRAIL_MODEL` | Separate guard model. The default is `openai/gpt-oss-20b`. |
| `GROQ_FALLBACK_MODELS` | Optional ordered, comma-separated Groq model IDs. Empty by default. Configure at most two. |
| `LLM_MAX_RETRIES` | Total generation attempts across all models, including the first. Defaults to three, bounded to one through eight. |
| `LLM_RETRY_MIN_WAIT`, `LLM_RETRY_MAX_WAIT` | Exponential jitter limits in seconds. Defaults are 2 and 10. |

The gateway fixes the provider and API base in code. During a temporary 502, 503 or 504 it advances to the next configured model within the same attempt budget. A burst 429 retries the same model. Daily exhaustion, authorization failures and a provider wait beyond the configured budget end the request. Each attempt has a 30-second provider timeout. A stream can fail after HTTP 200. Clients should accept completion only after the SSE `done` event and handle an `error` event or a disconnect.

## Interfaces and operations

The synchronous and asynchronous SDK adapters are `execute_gateway_chat` and `aexecute_gateway_chat` in `app.gateway`. Both accept chat messages and an optional JSON response format. The API uses `POST /query` for a complete answer and `POST /v1/chat/stream` for SSE. The final response includes the generation model and available usage. The stream also reports server-side time to first visible answer token.

Logfire records retry attempts by exception class. Existing LangChain and LangSmith tracing remains configurable. Treat optional prompt and response tracing as sensitive and configure access and retention before enabling it. The application can run with remote trace export disabled.

Rebuild the API image from the repository root using `docker build -t trustrag-api .`. Inject the variables above alongside the existing database, Qdrant and API authentication settings. Check `/ready` for application readiness, then exercise both query routes with a document-backed question to confirm provider access. A readiness probe alone does not exercise generation.

See [Groq support in LiteLLM](https://docs.litellm.ai/docs/providers/groq) and the [migration verification](../LITELLM_MIGRATION_REPORT.md).
