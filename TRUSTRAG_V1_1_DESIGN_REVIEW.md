# TrustRAG v1.1 · Interface design and API review

Step 0 · Proposed for review against commit `20c16e29abf8fea10da6550cbd482d0c6589d71c`

**Recommendation** — Build the first release around a question, a readable answer and the evidence for each citation. Use the existing authenticated API. Keep the evaluation view historical and read-only. Defer document administration to a separate authorization decision.

## 1. Contract verified from the backend

Generated [OpenAPI snapshot](scratch/trustrag-v11-openapi.json) locally with FastAPI’s `app.openapi()` in offline mode using memory-only Qdrant. This is an ignored local review artifact. The schema reports OpenAPI 3.1.0, TrustRAG Enterprise API 0.1.0, 9 paths, 10 operations. The API version and UI release number are independent. No repository AGENTS.md or project-specific contributor instructions were found.

### Routes

Paths below are relative to FastAPI. The proposed browser proxy strips the prefix `/api`. Direct backend and proxied paths must not be mixed in one client.

| Route | Request and behavior | Success and exceptions |
| --- | --- | --- |
| GET `/` | Public liveness | JSON `message`. A running process can have an empty index. |
| GET `/ready` | Public check of nonempty collection, dense size, required sparse index and chat storage read | 200 with `status=ready` or 503. No generation probe. |
| GET `/config` | Authenticated runtime settings and key check | 200 with `GROQ_MODEL`, `GUARD_MODE`, `code_default_guard_mode`, `GUARDRAIL_MODEL`, `guard_model_used`, `RETRIEVAL_MODE`, `RERANKER_RELATIVE_MARGIN`, `RERANKER_MIN_SCORE`, `QUERY_REWRITE`, `model_warnings`. No identity, role, permissions list or trace entitlement. |
| GET `/graph` | Authenticated, opt-in workflow preview | PNG when enabled. Disabled gives 404, rendering failure 503. Omit from product navigation. |
| POST `/query` | Authenticated stateless JSON question. A thread ID here provides no persisted conversation semantics. | JSON answer with variable fields. Guard outage gives 503 with `detail.code=guard_unavailable` and `retryable=true`. Other processing failures can be generic 503. |
| POST `/v1/chat/stream` | Authenticated JSON question with persisted conversation | 200 `text/event-stream`. Checks ownership before streaming. See lifecycle below. |
| GET `/v1/threads` | Authenticated owner’s conversations | Array of `id, title, created_at, updated_at` sorted by latest update. No pagination, search or message preview. |
| GET `/v1/threads/{thread_id}` | Authenticated owner’s thread | Summary plus chronological `messages`. Other owner 403, missing 404. |
| DELETE `/v1/threads/{thread_id}` | Authenticated owner only | 200 JSON `status=ok, message`. Other owner 403, missing 404. Deletes feedback, messages and thread transactionally. Separate checkpoint cleanup is best effort. Avoid promising complete erasure. |
| POST `/v1/feedback` | Authenticated JSON `message_id` (1–128), `rating` (`up` or `down`), optional nullable `comment` (≤4,000) | 200 `status=ok, feedback_id`. Missing, foreign or non-assistant message gives 404. Inserts a new row each time. Prevent double-submit. No feedback read or edit operation. |

FastAPI also registers `/openapi.json`, `/docs`, `/docs/oauth2-redirect` and `/redoc`. Keep the browser proxy limited to application paths. These documentation routes are outside the ten operations.

### Identity, scope and errors

- The product profile must use `AUTH_MODE=apikey` and `DOCUMENT_ACCESS_MODE=restricted`. Send a per-user TrustRAG key in `X-API-Key` over same-origin HTTPS outside loopback. Validate with `GET /config` before opening history. A successful call alone cannot prove the server requires keys. Verify rejection without a key in deployment tests.
- The server compares the key against the allowlist and maps its SHA-256 fingerprint to a policy subject. The subject and sorted exact-source grants determine history ownership. Keys for one subject can share history. Grant changes isolate earlier transcripts. An empty source grant yields no evidence. Qdrant filters and post-selection checks enforce scope.
- Anonymous mode accepts identity hints or an HttpOnly `trustrag_user_id` cookie. This is a demo identity. It provides no authenticated API-key session. There is no account, refresh, logout or revocation endpoint.
- 401 clears key, in-flight requests, editor drafts, conversation state and all cached data. A 403 on authentication prevents workspace entry. A thread-specific 403 evicts that thread and its evidence. A 404 on history refreshes the list. Validation returns generic 422 `detail`. Respect HTTP 429 and any valid `Retry-After`. Storage outages can return 503 with `Retry-After: 3`. Treat unknown errors as generic and retain the correlation ID. Do not render raw response bodies.
- A valid UUID `X-Request-ID` is accepted or created and returned. Normal responses set `nosniff` and default to `no-store`. Query and chat are peer-IP limited, default 60/minute. A shared reverse proxy can pool that allowance. Do not trust client-supplied IPs. Compose disables cross-origin access. The configured CORS middleware does not expose custom response headers to cross-origin scripts.

### Question and answer semantics

Both POST operations require `q`, trimmed to 1–8,000 characters. Optional nullable `thread_id` accepts 1–128 characters, with no UUID format enforcement. Optional nullable `retrieval_mode` accepts `tinybert`, `rrf`, `fusion`. Omit the mode to follow server settings. Encode IDs as individual path segments. Cloudflare's existing thread path allowlist is narrower than the backend's input constraint.

Only `/query` accepts `return_trace`, `reranker_margin`, `reranker_min_score` (each threshold 0–1), and `candidate_limit` (1–100). Non-null body overrides win over `X-Reranker-Margin`, `X-Reranker-Min-Score`, `X-Candidate-Limit`. Leave overrides out of normal chat. Its JSON response includes `question, answer, status, outcome, sources, retrieval_mode, model_used, guard_model_used`, with conditional guard, usage and citation fields. Technical sources here are formatted passage **strings** containing up to 4,000 content characters each. The client should discard `thought_process`, full prompts, raw traces and context. Never fall back to this operation automatically after a stream failure.

### Streaming and durable history

Use a JSON POST with fetch and an incremental UTF-8 SSE decoder. Check HTTP status and media type first. Buffer partial lines and dispatch complete events on blank lines. Handle LF, CRLF, multiline data and frames split across network reads. Ordinary EventSource cannot send the required body and application key.

1. Omit `thread_id` on first send. The server derives a title from the first 40 question characters and supplies `X-Thread-ID` on the new stream. Capture it immediately. A supplied ID can create a missing thread with a generic title, so load a resumed thread before sending. A new empty draft stays local.
2. `status` carries `stage` of `guard`, `retrieval` or `generating`. Stages can be skipped. Never infer progress percentages from these strings.
3. Technical turns emit `sources`, an ordered array of `{id, source, section, page?, snippet}`. Page can be null. Snippets have at most 300 characters. IDs may be fallback values like `doc-1`. Preserve the order for that answer. An empty list is valid.
4. A restricted `trace` may follow sources. Streaming requires both server opt-in and `X-Eval-Trace: true`. Synchronous trace also accepts the body flag under server opt-in. The shipped Compose and Worker profiles disable tracing. Do not request it or cache raw frames.
5. Append only validated `token.delta` strings. A command-only answer may arrive in one token. Announce stage and completion to assistive technology instead of every token.
6. Require a valid terminal `done` with a message ID, recognized outcome and answer text. Fields include `model_used` (nullable), `retrieval_mode`, `guard_model_used`, `latency_ms`, `time_to_first_token_ms` (nullable), `usage`, and conditional `guard_mode, status, guard_reason, cited_source_ids, invalid_citation_numbers`. Usage may be empty or contain integer `prompt_tokens, completion_tokens, total_tokens`. Missing values stay unavailable. `generated` signals delivery only. `conversation` is social chat. `policy_refusal` and `insufficient_evidence` are explicit completed outcomes. Both can carry display text. A refusal can also arrive with nonempty sources.
7. Terminal `error` carries `code, message, retryable`. Handle `guard_blocked`, `guard_unavailable`, `rate_limited`, `quota_exhausted`, `no_context`, `internal`. Use neutral copy for generic failure. A provider-specific cause cannot always be distinguished. Malformed data, disconnect or EOF before completion leaves an incomplete turn even after HTTP 200 or partial tokens. Stop via AbortController, mark stopped and reconcile with server history. Client abort cannot guarantee upstream cancellation. Never replay automatically.

The chat store uses SQLite by default or PostgreSQL via `CHAT_DATABASE_URL`. `DATABASE_URL` separately controls checkpoints. A user turn starts pending. Assistant insertion completes its parent atomically. Handled cancellation or exceptions mark an outstanding parent failed. Availability of the saved reply can precede delivery of `done`. Refetch before any retry. Only one local send per thread at a time.

History returns `id, role, content, created_at` and optional nullable `sources, turn_status, reply_to`. Role is user or assistant. The user turn can be pending, completed, failed or unset for older records. The assistant can link to the parent via `reply_to`. The responder reads six recent eligible messages, up to 1,000 characters each. The UI can show the complete transcript. Saved replies lack terminal outcome, usage, latency and separate citation arrays. Avoid recreating these from text.

**Schema limitations.** The generated schema describes thread and feedback responses and request bodies. It omits the API-key scheme, most runtime errors, custom response headers and event unions. It declares unconstrained JSON for chat, graph, query, health, config and delete. The runtime 422 body also differs from the generated validation schema. Generate TypeScript for declared shapes and validate the remaining wire formats using Zod and recorded contract tests.

Sources — [FastAPI](app/main.py), [schemas](app/models/api_schemas.py), [chat](app/api/routes/chat.py), [thread routes](app/api/routes/threads.py), [feedback](app/api/routes/feedback.py), [error mapping](app/api/errors.py), [auth](app/api/auth.py), [document policy](app/api/document_access.py), [persistence](app/models/feedback_db.py), [pipeline](app/agents/pipeline.py).

## 2. Feature support matrix

| Experience | Support | Proposed behavior |
| --- | --- | --- |
| Protected workspace, sign-out | Client plus API key | Memory-only credential. Reset on sign-out, refresh or invalid credentials. Keep settings limited to local preferences. |
| Streamed answers and stop | Supported with limits | Fetch stream, progress stages, cancel, incomplete state and history reconciliation. Distinct refusal, safety outage, rate limit, quota and generic error states. |
| New, resume, delete, filter | Supported | New on first send. Search loaded titles locally. Confirm deletion by title. No server paging or transcript search. |
| Rename, edit, branch or regenerate | Missing | Hide these actions. Offer **Ask in new chat** with a prefilled draft and explicit send. Previous context is excluded. |
| Answer actions | Client | Safe Markdown, highlighted code, plain-text copy and per-block copy. Keep citation chips outside code and copied command strings. |
| Source inspection | Partial | Number by the original one-based array position. Resolve numeric prose references within one answer, including after reopening. Flag invalid numbers without a destination. Separate returned evidence from explicit citations. |
| Excerpts and highlights | Partial | Show authorized source, section, available page, evidence ID and exact snippet. Highlight the selected excerpt or literal text matches only. No span offsets, original-file URLs or verified entailment. Use terminal IDs for command citations when available. Reopened command-only replies can lose that attribution. |
| Feedback | Supported | Enable after a persisted assistant ID. Optional comment. Avoid claiming an earlier rating on reload. |
| Document library and ingestion | Missing over HTTP | Operator ingestion handles PDF, DOCX, TXT, Markdown, PPTX and HTML. Hide upload, list, status and deletion controls. Evidence snippets cannot enumerate an authorized library. |
| Per-answer diagnostics | Partial | Live terminal total latency, TTFT, models, mode and reported usage. Restrict to the current session. No stage timings in ordinary responses. |
| Ranking diagnostics | Restricted | Trace can carry selected IDs, source, section, chunk index, generic score and optional rerank score, alongside sensitive content. No dense/BM25 decomposition. A generic score can be fused or dense. Omit raw trace access and untyped score labels. |
| Evaluation dashboard | Historical artifacts only | Use a reviewed subset of aggregates, denominators, dates and sanitized failure categories. No evaluation service or live operational dashboard. |

The [Streamlit client](ui/app.py) already supports an API-key entry, session-local chat, source display, feedback, a current-thread delete action, stream handling and a stateless path. Retain it during validation. Add durable thread navigation in React. Exclude the legacy developer display of internal planning text.

## 3. Missing capabilities

The backend lacks authenticated sessions, thread rename and branching, document management routes, durable answer diagnostics, per-user trace permissions and a live evaluation API. OpenAPI also omits some runtime contracts.

## 4. Minimal backend proposals

**No backend edits needed for the recommended initial scope.** Each item below describes a future change requiring separate approval. None is an existing operation.

1. **Contract fidelity** — Add response models, API-key security metadata, typed event descriptions and response headers to FastAPI. Add a stable generation-unavailable error classification if the UI must distinguish provider outages from other internal faults. Keep existing consumers compatible.
2. **History parity** — Persist a bounded allowlist of outcome, citation IDs and invalid numbers with the assistant reply in the same transaction. Return nullable metadata for older records. Preserve ownership checks. Add an owner-checked title update only if rename is approved. True regeneration needs an explicit parent turn, branch semantics, concurrency checks and an idempotency key.
3. **Document lifecycle** — Start with a policy-filtered read-only inventory using stable document IDs and verified index metadata. Define a separate management privilege first. Existing read grants do not authorize writes. Only then consider upload, job status and deletion. Validate type, signature, size, parser limits, paths and ownership server-side. Isolate parsing, scan files, reject overwrites and keep partial indexes invisible. Coordinate revocation, manifest changes, point deletion and retained transcripts. A browser must never choose a tenant, filesystem path or Qdrant filter.
4. **Persistent login** — If required, add a server session exchange and revocation with short-lived opaque Secure, HttpOnly, SameSite cookies, CSRF checks and grant revalidation. A session service changes the trust boundary. For now, the user supplies a TrustRAG application key each session.
5. **More diagnostics** — Require an explicit server entitlement. Return only allowlisted timings and clearly named score types if actually measured, scoped to the authenticated answer. The current server-wide trace switch cannot provide per-user privileges. A client toggle may expand already permitted values only.

## 5. Frontend architecture

- Isolate a future `frontend/` workspace and lockfile from the root Wrangler tooling. React 18 with strict TypeScript, Vite, React Router and Tailwind CSS. Check each package's React peer ranges, Node engine, support and advisories before installing. Use shadcn/ui primitives, Lucide React icons and Recharts. No dependency versions have been selected in this review.
- Proposed client routes are `/connect`, `/chat`, `/chat/:threadId` and `/evaluations`. Keep settings in an accessible dialog. Ship only supported destinations. Guard workspace routes and clear any private view on identity changes.
- Organize `src/` around app shell and routes, features for auth, threads, chat, evidence and evaluations, shared UI, generated API types, runtime schemas, transport and tests. React Hook Form and Zod validate forms. Use TanStack Query for config, readiness, thread lists/details and mutations. Use Zustand for ephemeral selections, drawer state and display preferences. Keep the credential in a private in-memory transport closure. Never use it as a cache key, URL, log field, persisted state or build variable.
- Isolate caches with a random session generation. Abort and discard stale responses on sign-out, key replacement and thread switches. Keep active stream data outside ordinary query caches. Mutations have no automatic retry. Reconcile on completion, reconnect and uncertain cancellation. Provide route error boundaries, skeletons, empty views and retry controls for safe reads.
- Render Markdown through a constrained syntax tree with raw HTML and remote media disabled. Allow safe HTTP(S) links after URL validation. Block embedded credentials and active schemes. Isolate external navigation. Use local highlighting and fonts. Keep the key field out of analytics. Browser memory still exposes credentials to malicious script.
- Use a same-origin Vite proxy in development and an unprivileged multi-stage Nginx image in Compose. Bind local ports to loopback. Forward API requests to the internal FastAPI service. Preserve request/thread headers, disable SSE buffering, caching and compression for the stream, and set an appropriate read timeout. Separate SPA fallback from API errors. Use restrictive same-origin CSP with objects and framing disabled, nosniff, a restrictive referrer policy and permissions policy. Test library styles under CSP. Public Vite settings may hold a relative API path only.
- Current [Compose](compose.yaml) runs API on 8080 and Streamlit on 8501 in a shared network namespace. It uses restricted policy, local state and disabled tracing. Both [API](Dockerfile) and [UI](ui/Dockerfile) use Python 3.11, separate dependency stages, non-root Amazon Linux runtimes and health probes. Preserve both while validating a separate optional frontend service. Keep the existing Worker pointed at its current targets. Future routing changes require approval.
- [CI](.github/workflows/validation.yml) runs API tests and image builds, main/tag advisory and Trivy gates, npm audit and a Wrangler dry run. Add independent frontend validation and equivalent image security checks. Preserve [Cloudflare hold](wrangler.jsonc), empty routes, disabled previews and workers.dev. The [security audit](FINAL_SECURITY_AUDIT.md) and [current scan evidence](evals/cloudflare_20261215/checks.json) cover different images. Live access, privacy, recovery and deployment decisions remain open. No provisioning is part of the frontend work.

### Evaluation data boundaries

The [Atlas study reported 14 December 2026](GENERALIZATION_AND_RELIABILITY.md) is a historical synthetic holdout. Use its report date explicitly if a run timestamp is unavailable. Read allowlisted aggregates from [quality](evals/generalization_20261213/quality.json) and [summary](evals/generalization_20261213/summary.json). Preserve the study's metric definitions and distinguish per-answer, per-task, per-reference and per-claim units.

| Historical Atlas measurement | Baseline | Candidate |
| --- | ---: | ---: |
| Final source Recall@5, 55 answerable questions | 92.73% | 98.18% |
| Correct and complete | 45/55 | 52/55 |
| Relevant, covering requested facts | 45/55 | 52/55 |
| Accurate inline references | 54/56 | 69/70 |
| Strict claim support, faithfulness proxy | 64/65 | 79/79 |
| Multi-source answers | 6/15 | 13/15 |
| Task success | 52/64 | 60/64 |
| Single-client end-to-end p95, 64 tasks | 1,443.86 ms | 3,066.68 ms |

Show both improved task completion and increased tail latency. Sanitized failure examples include t25 (missing source in candidate pool), t55 (partial multi-source answer) and t50 (guard refusal). Exclude raw prompts, answers, full paths, traces, credentials and private labels. Bundle only aggregates cleared for public distribution. Protected SPA routes cannot secure static assets. The historical 92/100 is an engineering acceptance score. Keep it outside answer-quality charts.

## 6. Layout and original visual identity

**Design direction** — Let readers follow a claim from the answer to the passage and back without losing their reading position. Use a custom TrustRAG wordmark with an open bracket and a short inset line evoking a passage marker. Repeat that line beside selected evidence. Lucide React supplies all action icons. Use shape and text with color for state.

| Area | Desktop behavior | Narrow screens |
| --- | --- | --- |
| Header | 56 px, workspace label, API readiness, settings. State provider availability separately when known. | Condense to title and named icon buttons. |
| Left rail | 248 px, New chat, filter by title, history grouped by recency, Evaluations. | Modal navigation drawer, active conversation announced. |
| Reading column | Flexible, prose capped near 72 characters per line. Quiet user bubbles, open assistant text. Composer anchored below transcript. | Single column, keyboard-aware composer, horizontally scrolling code. |
| Evidence panel | 360 px collapsible, selected passage first, nearby references and a Details tab. No empty panel on a new chat. | Tablet uses an overlay. Mobile opens a full-height drawer with a return-to-citation action. |

**Interaction** — Select a numbered reference to open its exact source, highlight that excerpt and preserve message position. Escape returns focus to the invoking chip. Keep the original reference numbers when grouping passages by document. Give each chip an accessible source label. Show commands in clean copyable blocks with references below. Keep a visible Stop action during delivery. Enter sends, Shift+Enter adds a line, and IME composition must finish before sending. Auto-scroll only while near the bottom. Otherwise show Jump to latest.

**Tokens** — Geist or system sans, Geist Mono for code and measurements. Body 16/26 px, navigation 14/20, metadata 13/18. Use a 4 px spacing scale, slim dividers, 8 px control corners and minimal shadows. Light surfaces use paper #F7F8FA, white and ink #17212B with deep teal #00665F. Dark surfaces use #101518 and #182125 with text #E6EEEF and mint #67DCCE. Check contrast for every interactive state, visible keyboard focus, reduced motion, zoom and touch targets. Use a restrained focus outline with offset. Avoid stock images and decorative charts.

**Evaluation view** — Put dataset, date, sample size and historical label above a compact comparison table. Add a Recharts paired dot or bar plot for comparable rates, a separate latency plot with time units and an accessible table equivalent. Show failure categories in a filterable list. Dashboard selection must never change live retrieval settings.

## 7. Incremental delivery and review gates

| Phase | Deliverable | Acceptance focus |
| --- | --- | --- |
| 1 | Isolated toolchain, compatible dependencies, tokens, route shell, generated types and runtime validators | Reproducible install, schema drift, no secrets in bundle |
| 2 | Connect flow, protected layouts, themes, adaptive navigation | Invalid credentials, cross-key cache clearing, focus and keyboard travel |
| 3 | Streaming chat, citations, history, stop, copy, feedback and errors | Split frames, interrupted turns, terminal refusals, rate and provider failures, command references, safe Markdown and owner isolation |
| 4 | Document scope review | Proceed with server-backed operations only after separate approval. Otherwise record deferral and retain evidence-only visibility. |
| 5 | Authorized answer details and historical evaluation | Missing usage, trace denial, artifact filtering, metric provenance and chart alternatives |
| 6 | Docker, Compose, CI, accessibility and documentation | Run Playwright for connect → stream → cite → reopen and interruption → recovery → sign-out. Exercise desktop, tablet, mobile and keyboard. Verify CSP, proxy streaming, image gates and screenshots. |

At each phase run ESLint, Prettier checks, strict type checking, relevant Vitest and React Testing Library tests, and the production build where applicable. Report files, checks, failures, limitations and any mocked dependencies. Pause for review before the next phase. Rerun relevant backend regressions for any separately approved server work.

### Step 0 checks

44 passed with one warning across `tests/test_v1_endpoints.py`, `tests/test_v1_security.py`, `tests/test_readiness.py` and `tests/test_production_boundaries.py`. These are offline backend tests including mocked model and retrieval dependencies. [Local JUnit results](scratch/v11-step0-tests.xml). This review did not exercise a deployed browser session, cloud services or paid inference. Frontend lint, type checks, builds and browser tests begin after approval.

**Decision requested** — Approve Phase 1 only, using the existing backend, memory-only application keys, a same-origin proxy and historical evaluation data. Document administration, persistent sessions and server changes have separate approval gates.
