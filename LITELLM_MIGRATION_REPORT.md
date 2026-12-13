# TrustRAG generation gateway migration

December 12, 2026 · Python 3.11 · Groq generation model `qwen/qwen3.8-27b` · guard model `openai/gpt-oss-20b`

## Outcome

TrustRAG can generate cited answers using its existing Groq credential. The application calls Groq directly through the in-process LiteLLM SDK. Both query endpoints completed all three of their preselected live cases. The production Docker image starts with a Groq-only generation configuration and supports the existing replicated PostgreSQL chat store. Four published advisories against a shared dependency remain open. This migration does not establish enterprise readiness or revise the historical application score.

## Diagnosis and architecture

The previous native client sent completions to Portkey using a Portkey key, a Groq integration slug and optionally a saved cloud routing configuration. The LangChain planner used a separate OpenAI-compatible Portkey endpoint. A recorded provider recheck returned HTTP 401. In the same validation period, the application returned HTTP 503 on three synchronous requests and three SSE error events after successful retrieval. The user reported that the dashboard requested organization membership. The available evidence establishes failed gateway authentication. The precise account, organization or key lifecycle event is unknown. [Provider recheck](evals/remediation_20261206/provider-recheck.json) · [Previous sync calls](evals/remediation_20261206/repeat/live.json) · [Previous SSE calls](evals/remediation_20261206/repeat/live-stream.json)

The query pipeline and graph responder now share a synchronous LiteLLM adapter. The planner uses the same adapter through a LangChain runnable. A native asynchronous adapter supports ordinary completions, structured JSON and streaming. Both adapters fix the destination to Groq's HTTPS API and apply its provider prefix to the configured model ID. The existing guard independently calls Groq before generation. The SDK avoids an extra deployed proxy, credential store and network hop for this single-provider application. [Gateway code](app/gateway/client.py) · [Groq integration](https://docs.litellm.ai/docs/providers/groq)

| Condition | Gateway behavior |
|---|---|
| Temporary 502, 503 or 504 | Try the next explicitly configured Groq model within the same total attempt budget. Empty fallback configuration keeps the primary. |
| Burst 429, transient connection error or timeout | Retry on the same model. Apply exponential jitter or the provider's retry delay. A delay beyond the configured wait budget ends the request. |
| Daily quota, invalid credential or forbidden request | End the request. Keep the same account and credential. |
| Streaming | The retry boundary includes the first SDK read. After the first chunk, an interrupted stream fails and closes. The existing chat pipeline marks the turn failed and excludes it from later memory. |
| Blank or malformed output | Reject empty synchronous completions, missing choices and unfinished streams. The application also requires visible answer text before committing a turn. |
| Observability | Logfire records model, attempt and error class. The LangChain planner exposes model and usage metadata to configured tracing. API errors omit upstream exception bodies. Remote trace delivery was disabled during validation. |

The default is three **total** attempts and a 30-second provider timeout per attempt. SDK retries are disabled. There is no shared cross-request circuit breaker. Daily quota and authentication errors fast-fail on each request. The previous hosted configuration could not be inspected, so its cache, circuit breaker and fallback policies cannot be certified. The responder no longer reports speculative cache hits or misses.

## Live validation

The harness ingested the same 16 fictional documents as the independent audit, across six file formats. FastAPI TestClient sent authenticated requests through the actual routes, real guard, local embedding model, hybrid retrieval, reranker and externally authenticated Groq inference. The only generation wrapper measured elapsed time and forwarded every argument to the real gateway. The factual and citation checks used the frozen expected values and source documents. API traffic between the harness and FastAPI was in-process. Frontend, public ingress and remote tracing backends were outside this measurement. [Harness](evals/litellm_migration/live.py) · [Per-request answers and citations](evals/litellm_migration/live.json)

| API route | Frozen cases | Required outcome |
|---|---|---|
| `POST /query` | a01, a02, a04 | Rejected manifests retained for 37 hours, exact namespace-specific quarantine command, and the node-drain pause setting. |
| `POST /v1/chat/stream` | a03, a05, a06 | Correct eviction delay and snapshot restore evidence, visible token events, valid citations, final usage and a terminal `done` event. |

All six answers contained the expected facts and mapped their citations to the expected source. Each response identified the configured model, reported positive generation usage and had zero invalid citation numbers. All three streams produced visible tokens and ended with `done`. Native async JSON returned the requested object with 33 reported tokens. A separate native async stream returned the expected word with 21 reported tokens. [Live evidence](evals/litellm_migration/live.json)

Fallback, 429 and 401 behavior were exercised with controlled failures. Partial streams were interrupted locally, including the async path. This avoids deliberately exhausting a live quota or changing the deployed model. No live provider outage, failover SLA, sustained load or billed cost was measured. The live guard allowed the six document-backed questions. Malformed guard decisions and provider failure followed the existing offline fail-closed tests.

## Historical comparison

The three cohorts use matching route and case IDs and the same fictional corpus. The older successfully operating Portkey run predates subsequent application changes. Guard decisions, provider load, local load, timing and prompts across releases can differ. The recent Portkey authentication failure cohort has no successful generation latency. These are observed samples, too small for a causal speedup, an availability SLA or tail-latency estimates. Token figures are generation usage returned through the adapter. They exclude guard usage. [Paired comparison](evals/litellm_migration/comparison.json) · [Comparison code](evals/litellm_migration/compare.py)

| Metric | Older Portkey run | Portkey authentication failure | Final LiteLLM run |
|---|---:|---:|---:|
| Sync requests with generated answers | 3/3 | 0/3 | 3/3 |
| Sync median end-to-end latency, completed requests | 7.78 s | Unavailable | 2.39 s |
| Sync median generation call duration | 329 ms | Unavailable | 186 ms |
| Sync mean generation tokens, completed requests | 202.3 | Unavailable | 201 |
| SSE requests with generated answers | 1/3 | 0/3 | 3/3 |
| SSE median end-to-end latency, completed requests | 35.00 s (n=1) | Unavailable | 2.85 s (n=3) |
| SSE median server time to first visible token | 28.71 s (n=1) | Unavailable | 2.25 s (n=3) |
| SSE mean generation tokens, completed requests | 204 (n=1) | Unavailable | 200 (n=3) |

The paired evidence supports restored generation on this cohort. The older streaming latency represents only a03. The cost of a request, actual customer billing, and the effect of gateway replacement alone on latency cannot be inferred from these samples.

## Regression and deployment checks

The complete final suite passed **212 tests** in 198.89 seconds, including the previous 204 tests and eight migration cases. There were two warnings, a dependency deprecation and a local-Qdrant payload-index warning. The first migration run had 208 passes and one failure. The responder had retained a direct reference to the gateway function, bypassing the existing caller's test substitution. Restoring lookup through the gateway module fixed that regression without changing the grounding prompt or the test assertion. Tests cover bounded attempts, same-model 429 retry, explicit 503 fallback, non-retryable authentication errors, quoted retry delays, first-read fallback, empty completions and failed stream cleanup. [Initial failure](evals/litellm_migration/initial-suite.xml) · [Final JUnit results](evals/litellm_migration/final-suite.xml) · [Gateway regression cases](tests/test_litellm_gateway.py)

The final Linux image passed its build-time dependency check, ran as UID 10001 and reached readiness on two API replicas sharing PostgreSQL 16. Both read the same owner-scoped thread. The surviving replica read the thread after one replica stopped. A dump restored into a separate database preserved its content and completed state. The final container's hard-split retrieval run reproduced all 20 archived ranked ID lists and per-query recall values. Mean recall was 0.322917 in both images. That result measures preservation of the existing ranking, including its misses. [Recovery drill](evals/litellm_migration/image/deployment.json) · [Image ranking](evals/litellm_migration/image/image-ranking.json)

## Dependencies and security

Both dependency manifests pin the base Python package `litellm==1.113.0`. The final production inventory contains LiteLLM and omits the Portkey SDK. PyPI listed the selected wheels as available and the exact-version OSV query and PyPI release metadata returned no current LiteLLM vulnerability matches. This is a dated advisory check. SDK telemetry and message logging are disabled in the adapter, and the application uses the SDK's bundled model cost map. The Docker build context excludes local credentials. [PyPI release](https://pypi.org/project/litellm/1.113.0/) · [Upstream security advisories](https://github.com/BerriAI/litellm/security/advisories) · [Release check and hashes](evals/litellm_migration/package-check.json)

OSV matched four advisories for `orjson==3.13.0` among 208 installed Python distributions. The same version was present in the archived pre-migration image. PyPI listed 3.13.0 as its latest release at verification. Treat these findings as an open production risk and recheck a patched release when published. The migration did not assess the reachability of each advisory through TrustRAG. [Previous inventory](evals/remediation_20261206/image-inventory.json) · [PyPI release history](https://pypi.org/project/orjson/#history) · [PYSEC-2026-4403](https://osv.dev/vulnerability/PYSEC-2026-4403) · [PYSEC-2026-4404](https://osv.dev/vulnerability/PYSEC-2026-4404) · [PYSEC-2026-4405](https://osv.dev/vulnerability/PYSEC-2026-4405) · [PYSEC-2026-4406](https://osv.dev/vulnerability/PYSEC-2026-4406)

A local LangChain collector captured a planner run with model and token metadata. Its trace excluded the synthetic provider credential, and the configured Groq key did not occur in the captured live log. These checks cover the tested trace and log. Hosted LangSmith and Logfire export and retention settings require verification in the target deployment. [Trace check](evals/litellm_migration/trace-check.json)

The PyPI SHA-256 digests matched both downloaded platform wheels. All 4,653 LiteLLM package files in the production Linux image matched its wheel. On Windows, 4,652 matched byte for byte. The remaining file was the bundled `cl100k_base` tokenizer cache. Its installed digest matched the tokenizer library's expected digest, and converting its LF line endings back to CRLF reproduced the wheel digest exactly. [Wheel verification](evals/litellm_migration/wheel-verification.json)

The scan covers Python package versions. It does not assess kernel or OS packages, runtime exploitability or every future registry resolution. The build pins direct dependencies and resolves transitive versions at build time. Review the inventory and rerun the image scan on any rebuild. [Image package inventory](evals/litellm_migration/image/image-inventory.json) · [OSV matches](evals/litellm_migration/image/image-advisories.json)

## Files and deployment

| Area | Changes |
|---|---|
| Runtime | `app/gateway/client.py`, gateway exports, `app/config.py`, planner and responder adapters, and usage reporting for synchronous chitchat in `app/agents/pipeline.py`. |
| Installation and defaults | `requirements.txt`, `requirements-prod.txt`, `.env.example`, CI gateway tests and the Dockerfile build comment. The existing Dockerfile installs the pinned SDK from the production manifest. |
| Operations and documentation | README, architecture diagrams, gateway and environment guides, evaluation documentation, UI plan reference and the guard token measurement script. |
| Evidence | Gateway retry test bindings, new adapter regression tests, and the `evals/litellm_migration/` harness and results. The existing regression, image scan and recovery runners accept a separate results directory to preserve archived evidence. |

1. Supply `GROQ_API_KEY` from the deployment secret store. Retain the existing `GROQ_MODEL` and `GUARDRAIL_MODEL`. Remove retired Portkey variables from deployment secret bindings when rolling out. Local secrets were not edited.
2. Leave `GROQ_FALLBACK_MODELS` empty for primary-only operation. To enable fallback, list up to two approved Groq model IDs separated by commas. Confirm model access and pricing for that account before opting in.
3. Install `requirements-prod.txt` for a Python deployment or build the API using `docker build -t trustrag-api .`. Deploy with the existing database, retrieval index, document access policy, authentication and tracing settings. Portkey and a separate LiteLLM service are unnecessary.
4. Verify `/ready`, then send a question with a known source to both query routes using a deployment API key. Check the expected model, answer, cited source and usage. For SSE, require a terminal `done` event. [Configuration and deployment guide](DOCS/09_LLM_GATEWAY.md)

## Reproducing the measurements

Run from the repository root in PowerShell. The benchmark uses the frozen fictional fixture and the previously prepared local models and index under `scratch/readiness-ir`. The full suite creates disposable SQLite and in-memory Qdrant state. The live checks require the configured Groq credential and outbound HTTPS. The Docker drill creates temporary containers and databases, and leaves a tagged local validation image for inspection. The commands overwrite the migration result files.

```powershell
$env:TRUSTRAG_RESULTS_DIR = (Resolve-Path evals/litellm_migration).Path
.\.venv\Scripts\python -m pip check
.\.venv\Scripts\python evals/remediation_20261206/checks.py tests
.\.venv\Scripts\python evals/litellm_migration/live.py *> scratch/litellm-verified.log
.\.venv\Scripts\python evals/litellm_migration/trace_check.py
.\.venv\Scripts\python evals/litellm_migration/package_check.py
$env:TRUSTRAG_RESULTS_DIR = (Resolve-Path evals/litellm_migration/image).Path
.\.venv\Scripts\python evals/remediation_20261206/deployment.py
.\.venv\Scripts\python evals/remediation_20261206/scan_image.py
.\.venv\Scripts\python evals/litellm_migration/verify_wheels.py
.\.venv\Scripts\python evals/litellm_migration/compare.py
```
