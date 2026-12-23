# TrustRAG v1.1 frontend

Sign in at `/connect`. In `/chat`, select a suggested question to edit it or type your own. Enter sends and Shift+Enter inserts a line. Follow-ups use the server-issued thread ID. The active chat renders Markdown and highlighted code with separate copy controls. Select a sidebar title to load saved messages, inspect their citations and continue with the same thread ID. Select a numbered citation or the sources button below a completed answer to inspect passages. Press Escape or use Back to answer to return to the original control.

## Citations and evidence

Citation numbers use one-based positions in that answer’s ordered SSE `sources` array. The client checks reported invalid numbers and cited IDs when provided. A command-only answer can show unambiguous terminal citations separately. Code, links and incomplete responses stay free of citation controls. The evidence panel distinguishes cited and retrieved passages. Highlighting marks the entire returned excerpt, up to 300 characters. The API provides no span offsets or claim verification.

The panel uses only the supplied document name, section, optional page, evidence ID and snippet. IDs can be fallbacks. They do not establish chunk indexes. The client never requests document files or traces, and discards incoming trace events.

Expand **Retrieval insights** for the selected passage's position in the returned evidence, retrieval mode, server time to first token and total server latency when available. Evidence order does not establish a raw search rank. Ordinary SSE responses omit retrieval scores and per-stage timings. The client never requests evaluation traces or estimates these values. Saved conversations omit live timings.

## Historical evaluations

Open **Evaluations** from the sidebar to compare the Atlas synthetic holdout (64 tasks) and Lab development set (30 tasks) from the [14 December 2026 report](../GENERALIZATION_AND_RELIABILITY.md). The date is the report date. Each dataset compares its own archived baseline and candidate. The table exposes denominators and is available to screen readers in chart mode. Failure review separates task failures from citation issues on otherwise successful tasks.

The dashboard reads only [the public snapshot](public/evaluations.json). Static files are public even when the route requires sign-in. Keep source documents, prompts, answers, credentials and traces out of this file. From `frontend/`, run `node scripts/evaluations.mjs --check` to verify counts, source recall and latency against the archived records under `evals/generalization_20261213/`. The check runs offline. To intentionally refresh after reviewing those records, run `node scripts/evaluations.mjs` and inspect the output before publication.

## Conversations and feedback

A new draft stays local until the first streamed POST. Search filters the signed-in user’s loaded titles. Reopening uses `GET /v1/threads/{thread_id}` and validates the returned ID. The server supplies model context from up to six eligible messages, truncated to 1,000 characters each. Pending or failed turns remain visible. Previously saved answers lack live outcome and separate citation metadata.

Use the trash button beside a title and confirm to remove its messages and feedback through `DELETE /v1/threads/{thread_id}`. Checkpoint cleanup is best effort. Helpful and Not helpful submit a rating and optional comment to `POST /v1/feedback` with a saved assistant message ID. The server has no feedback read endpoint. The confirmation lasts only for the current view.

## Streaming

The client sends one authenticated JSON POST to `/v1/chat/stream` per turn. It reads UTF-8 SSE incrementally. A valid `done` event with a message ID, recognized outcome and nonempty accumulated answer is required for completion. Policy refusals and insufficient evidence are labeled explicitly. Server errors, invalid frames, timeouts, cancellation and premature EOF leave an incomplete response. There is no automatic replay. Stop cancels the browser request. The server may still finish and persist a reply. Switching conversations aborts the local stream and unloads the transcript. After cancellation or an interruption, refresh the saved conversation before sending again. Raw HTML and remote media are disabled. Links are limited to HTTP(S) destinations without credentials.

## Recovery

The client never automatically resends a question. A rejected HTTP 429 or 422 allows editing the question before a manual send. A valid Retry-After delay pauses sending for the workspace. After an uncertain delivery, check saved messages before continuing. If the server never supplied a thread ID, check recent chats for a saved conversation. Refreshing reads history without posting another turn. Pending turns stay locked until a subsequent read resolves them.

Safety refusals and insufficient evidence can be completed answers. Guard outages, throttling and provider quota exhaustion have distinct error codes. Other provider failures may be indistinguishable from internal errors. The UI uses generic generation or service failure labels and never displays raw provider diagnostics.

## Documents

Document management is off by default. An operator must configure API-key authentication, restricted document access and a policy file. Add an optional `upload_subjects` array to that file and restart the single API worker. For example, the following policy grants the `library` subject a private upload library. Replace the placeholder with the lowercase SHA-256 digest of a key already in the server allowlist.

```json
{
  "keys": { "<64-character SHA-256 digest>": "library" },
  "subjects": { "library": [] },
  "upload_subjects": ["library"]
}
```

Keys assigned to one subject share its library and history. Use separate subjects for separate users. Ordinary source grants never grant write access. The Documents page lists only uploads in the current scope. CLI indexes remain operator-managed. The owner scope depends on subject, source grants and upload privilege. Changing any of them isolates previous history and uploads. Operators should plan for retained data in old scopes when changing policy.

Open **Documents** from the conversation sidebar. Choose or drop one text-based PDF (up to 100 pages), DOCX or UTF-8 TXT file. Use a short ASCII file name beginning with a letter or digit. The app rejects duplicate names and SHA-256 content within the scope. Limits are 4 MiB per file, 50 entries per scope, 250,000 extracted characters and 256 chunks. The existing splitter may discard short or low-text inputs. Use trusted files only. The loaders run inside the API process without malware scanning or a parser sandbox.

The API accepts the file bytes at `POST /v1/documents` with the matching media type, fixed content length and URL-encoded `X-File-Name` header. It returns the created record, including the actual outcome. The page polls `GET /v1/documents` for server-received byte counts and indexing status. Fast transfers can finish between polls. `GET /v1/documents/{id}` checks an individual record. Only ready entries are eligible for retrieval. Raw files are temporary. Keep the chat database and Qdrant collection persistent and backed up together.

`DELETE /v1/documents/{id}` revokes retrieval before removing vectors. Retry deletion for **Cleanup required** entries, including interrupted indexing detected on restart. Remove failed entries before re-uploading. Deletion does not erase prior conversations, saved excerpts or answers already in flight. Use one API process and one mutation at a time. A dropped connection can leave a request running, so refresh the library before retrying.

## Local setup

Use Node 22.19 with npm 10.9 or a compatible supported version. Run these commands from `frontend/`. The root package belongs to the Cloudflare Worker.

```sh
npm ci --ignore-scripts
npm run dev
```

Open the loopback URL printed by Vite. The sign-in page works offline. The workspace needs a running API configured for `AUTH_MODE=apikey`, a restricted document policy and an authorized TrustRAG application key. Never enter provider keys. Vite forwards only the approved application paths to loopback port 8080. For a different API port, set `$env:TRUSTRAG_LOCAL_PORT = "8000"` in PowerShell before starting Vite. The optional public `VITE_API_BASE_PATH` accepts a same-origin prefix such as `/api`. Keep credentials out of Vite variables. A static build needs a separately configured HTTPS reverse proxy outside loopback.

## Access and privacy

- The client expects HTTP 401 from `GET /config` without credentials. It rejects anonymous mode, repeats the request with `X-API-Key` and validates the configuration. The API does not expose document policy mode. Operators must verify restricted mode separately.
- Requests omit cookies and refuse redirects. The application keeps the key in a private in-memory closure. Sign-out, page exit and denied title reads clear the credential, abort outstanding requests and discard cached titles and drafts. Sign-out cannot revoke a key. Untrusted scripts or browser extensions could still read credentials.
- `GET /v1/threads` supplies owner-scoped titles and timestamps. Search is local. Refresh conversations to recheck access. Revocation takes effect in the UI on the next protected read. Public `GET /ready` checks index and storage readiness only.
- Only appearance settings persist. The protected Phase 1 previews remain at `/appearance` and `/components`. Click the brand there to return to the workspace. Open the conversations drawer to sign out on small screens.

## Validation

```sh
npm run lint
npm run format:check
npm run typecheck
npm run api:check
npm test
npm run build
npm audit --audit-level=low
```

Playwright starts a preview of the built files on loopback port 4173. With an installed Chrome browser, use PowerShell from this directory.

```powershell
$env:PLAYWRIGHT_CHANNEL = "chrome"
npm run test:e2e
```

Alternatively install the Playwright browser with `npx playwright install chromium` and leave the channel unset. The desktop, tablet and mobile projects use synthetic API responses for repeatable navigation, focus, access reset and error tests. To capture screenshots, set `$env:TRUSTRAG_SCREENSHOTS="1"` before running the browser suite. The files go into the ignored repository folder `scratch/`.

For the separate real API check, build first and use the repository Python 3.11 environment with backend dependencies installed. Leave the default API prefix in place and ports 4187 and 18087 free.

```powershell
$env:PLAYWRIGHT_CHANNEL = "chrome"
$env:TRUSTRAG_TEST_PYTHON = (Resolve-Path ../.venv/Scripts/python.exe).Path
npx playwright test -c backend.config.ts
```

This launches the actual FastAPI handlers with a temporary restricted policy, disposable keys, local SQLite and an initially empty in-memory index. It skips the provider and model startup lifespan. The test process substitutes a deterministic guard, delayed model response, token counts and embeddings. It checks chat, cancellation and document upload, duplicate detection and deletion without inference. Use `npx playwright test e2e/documents.spec.ts` for the separate responsive document tests.

### Optional live chat check

Run the browser suites **one at a time**. Vite locks the preview directory. The Groq check shares ports 4187 and 18087 with the offline FastAPI test. It is excluded from the default tests and requires explicit authorization to consume Groq inference quota. Keep the provider key in the backend environment or the repository root's ignored `.env`. Only the temporary TrustRAG key enters the browser.

Build first. Use the same Chrome and Python settings as above. The Python environment needs the backend ingestion dependencies, locally cached Sentence Transformers weights, the BM25 snapshot and the FlashRank TinyBERT cache. Set `BM25_MODEL_PATH` to the directory containing the language files and `FLASHRANK_CACHE_DIR` to the directory containing the ranker model folder. With those prerequisites in place, run from `frontend/`.

```powershell
$env:TRUSTRAG_LIVE_GROQ = "1"
$env:TRUSTRAG_SCREENSHOTS = "1"
try {
  npx playwright test -c groq.config.ts
} finally {
  Remove-Item Env:TRUSTRAG_LIVE_GROQ, Env:TRUSTRAG_SCREENSHOTS -ErrorAction SilentlyContinue
}
```

The live fixture ingests only the fictional Kestrel and Willow documents into in-memory Qdrant. It runs the app's FastAPI lifespan, API-key checks, restricted policy, guard and generation path. It checks two streamed turns in one thread, opens evidence, signs out and back in, reopens the conversation and submits feedback. The fixture checks the local SQLite rows before discarding the temporary workspace. Optional screenshots go to `../scratch/p35-{light,dark,mobile,mobile-evidence}.png`. The mobile capture uses a narrow Chrome viewport. The regular Playwright suite separately emulates mobile touch input.

Provider responses can vary. An outage, rate limit or answer without the expected citation can fail the live test. Review the failure before deciding whether to spend quota on another run. This smoke test checks chat integration only. It does not measure corpus accuracy, restart durability or production capacity.

### Phase 3.5 observations

The live Chrome check saw 23 and 13 SSE token events for the two Kestrel replies. Both ended in `done`. These counts describe streamed events, not billable tokens. The cited passage supported the 45-day retention period, Amber Vault location and Friday restore tests. Signing in again restored both exchanges. SQLite contained four messages in one thread and one feedback row for the same owner.

Saved messages retain the numbered references and source list, so a chip still opens the correct excerpt after sign-in. The history endpoint omits `cited_source_ids`, so the panel labels the reopened excerpt “Retrieved passage”. Live replies with that metadata show “Cited passage”. The server also takes the first 40 characters of the question as the title, which can cut off a word.

## API contract

The checked-in `openapi.json` comes from the existing FastAPI app. To compare it with the backend, activate the repository's Python 3.11 environment with the backend dependencies installed, then run `npm run api:export -- --check`. Export runs in its own offline process without server startup. It uses an in-memory index and disables dotenv loading.

After reviewing a contract change, refresh the schema with `npm run api:export`, then run `npm run api:generate`. Commit both the reviewed schema and `src/api/generated.ts` together. `npm run api:check` verifies the generated types against the snapshot without Python. Runtime checks in `src/api/contracts.ts` cover the local API prefix, readiness, chat input and source shape. The backend schema lacks a complete description of the SSE events, authentication and several error responses. Use the [Step 0 review](../TRUSTRAG_V1_1_DESIGN_REVIEW.md) when implementing those integrations.

## Organization

- `src/main.tsx`, `src/app.tsx` and `src/routes.ts` configure TanStack Query, React Router and route-level recovery. The component gallery loads separately.
- `src/styles.css` defines Tailwind tokens, self-hosted Geist typography, appearance rules and responsive layouts. `public/mark.svg` contains the bracket-and-passage mark.
- `components.json`, `src/components/ui/` and `src/lib/utils.ts` provide the local shadcn/ui configuration, primitives and class merging. Controls use Radix, native form elements and Lucide icons.
- `src/features/appearance/` holds the workspace preferences in Zustand. `src/features/components/` demonstrates React Hook Form, Zod and Recharts.
- `src/test/`, colocated tests and `e2e/` contain the Vitest, Testing Library and Playwright checks.
