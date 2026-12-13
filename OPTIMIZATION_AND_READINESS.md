# TrustRAG remediation and production-readiness evaluation

**Release decision, 9 December 2026 — hold enterprise deployment.** The updated application recovered both sources for the previously missed port comparison, accepted all ten legitimate policy controls and recorded interrupted turns durably. On the new holdout, it still missed a required source on both cross-document questions. The configured generation gateway rejected live inference with HTTP 401. The evidence supports **Advanced Prototype, level 3 of 7**. There is no current end-to-end answer correctness or faithfulness result at the required release threshold.

## Engineering decisions

| Priority | Observed cause and user impact | Change and validation |
|---|---|---|
| 1. Data isolation, high severity | A caller with a valid key could retrieve every document in the collection. Revoking document access without isolating old chats would still expose saved evidence. | Implemented operator-managed source grants, enforced inside both hybrid prefetch branches and dense search. Both API routes, source cards and traces use the same permitted pool. Regression tests exercise real in-memory Qdrant, two identities, key rotation, empty grants and history after revocation. Restricted mode must be enabled for mixed-entitlement data. |
| 2. Durable execution, high severity | A provider could return an empty answer with HTTP 200. A partial stream could leave only an ordinary user message and contaminate future context. | Validate nonempty generations in sync and streaming paths. Persist a pending turn before the guard, mark handled failures, atomically link successful replies and exclude incomplete user turns from future prompts. A fault-injected empty sync response now returns 503. A streaming error leaves a user turn marked failed. |
| 3. Shared storage, high severity | The graph checkpointer's PostgreSQL setting did not move active API chat or feedback off SQLite. | Added a separate PostgreSQL chat connection, transactional schema setup and per-thread write serialization. SQLite remains available, including migration of existing tables. Exercised two API instances and a PostgreSQL dump/restore against disposable infrastructure. |
| 4. Guard quality and latency, high user impact | The filter treated internal runbook terminology and technical follow-ups as off-topic. Repeated client initialization and invalid-output retries added work. | Clarified technical scope and context handling, reused the model client, requested JSON from supported guard models and retained validation and fail-closed behavior. A contradictory allow decision requires revalidation. The same 20 live benign controls went from three false blocks to zero. |
| 5. Retrieval, high quality impact | Seven hard seed-test questions had no labeled evidence in the original candidate pool. Whole-query reranking also discarded supporting secondary passages. | Compared 15 and 30 candidates with the same encoders and filters. Retained 30 for TinyBERT after a development gain and no aggregate test regression. Added one bounded auxiliary search for missing literal values in explicit compound questions. It can contribute one extra authorized passage. |
| 6. Rendering, memory and operations | Numeric citations broke command-only output. A short follow-up could reach search without its subject. Dependency inventory showed affected Python packages. | Return a literal command only when it matches supplied source text, retaining citation metadata. Resolve elliptical turns against prior standalone user text. Added dependency consistency and regression gates, separately bounded provider calls, and return a sanitized 503 for chat storage outages. |

The product still routes through the shared serving pipeline. These changes add bounded work to the relevant request paths. They do not introduce a second agent runtime. The document policy is configured at deployment, avoiding schema changes to existing vector points. That makes correct source naming and synchronized policy rollout part of the access-control boundary. [Serving pipeline](app/agents/pipeline.py) · [Document grants](app/api/document_access.py) · [Chat storage](app/models/feedback_db.py) · [Boundary tests](tests/test_production_boundaries.py)

## Controlled results

The baseline is the prior independent audit of commit `c11aeba`. The optimization used the development split and the known audit failure traces. The Alder fixture is now a regression suite. The Nacre holdout was frozen before implementation, with six answerable and three negative questions across six documents. It provides a separate, small generalization check. All retrieval measurements below used local embeddings and ranking. The API retrieval runs used deterministic inference doubles. [Frozen criteria](evals/independent_20261206/protocol.md) · [Independent inputs](evals/remediation_20261206/heldout.json) · [Raw aggregates](evals/remediation_20261206/summary.json)

| Measure | Previous | Updated | Interpretation |
|---|---:|---:|---|
| Alder Recall@5, 20 answerable | .975 | 1.000 | All labeled evidence survived on the revised regression fixture. |
| Alder MRR@5 / nDCG@5 | 1.000 / .981 | 1.000 / 1.000 | The additional passage repaired secondary evidence. First-result relevance was already at ceiling. |
| Alder all-required multi-source coverage | 5/6 | 6/6 | The Kite/Alder port comparison now has both sources. |
| Alder context precision / empty retrieval on negatives | .900 / 3 of 5 | .900 / 3 of 5 | Missing upload size and timezone still attract plausible documents. |
| Repository dev Recall@5 / nDCG@5, 24 answerable | .6458 / .5483 | .6875 / .5756 | Increasing depth raised labeled candidate hits from 26 to 32. |
| Repository test Recall@5 / nDCG@5, 16 answerable | .3229 / .2900 | .3229 / .2900 | Labeled candidate hits rose from 12 to 15. Final test MRR remained .3125 and fixed Precision@5 remained .0875. |
| Live guard legitimate acceptance / out-of-domain rejection | 7/10 / 10/10 | 10/10 / 10/10 | These are topic discrimination controls. Live attack-detection and leakage rates remain unmeasured. |
| Policy-test wall p50 / p95 | 7.554 s / 21.488 s | .570 s / 5.363 s | Same 20 prompts and configured guard model. Provider conditions and host contention differed between dates. |
| Correct substantive answers from primary API | 6/9 answerable | 0/3 attempted answerable | Each new call reached generation and returned 503 after an upstream 401. The audit circuit breaker skipped the other cases. |
| Verified supported factual claims | 8/8 on the previous primary sample | Unavailable | No new substantive provider answer could be graded. |
| Empty completion / interrupted durable turn | HTTP 200 empty / no failure marker | HTTP 503 / failed marker | Tested with provider faults at the serving routes. |

On the Nacre holdout, Recall@5 was **.8333**, precision among returned passages **.9167**, MRR@5 **1.000** and nDCG@5 **.8710**. All three unanswerables returned zero passages. The register-to-team join returned only the handover document. The replica-count comparison returned only the Nacre deployment document. Top-1 relevance hid both missing second sources. Neither question has the missing literal that triggers the additional search. General multi-hop retrieval remains an open quality problem. [Holdout results](evals/remediation_20261206/heldout/retrieval.json) · [Development arms](evals/remediation_20261206/candidate-depth.json) · [Test arms](evals/remediation_20261206/candidate-depth-test.json)

The literal comparison was a known optimization case. Reranking the secondary clause still dropped its exact value. The retained fallback additionally requires a top hybrid result, a unique matching source within the candidate set and supporting terminology in the same sentence. Explicit user-specified reranking thresholds disable this fallback. The source filter applies before both searches. A test rejects ambiguous matches and a value that occurs in a different sentence from the relevant terminology. The original audit observer records the most recent search and rank call per turn. For compound recovery, the raw trace can therefore show the auxiliary candidate pool. End-to-end final evidence and wall time are still valid. [Regression results](evals/remediation_20261206/repeat/retrieval.json)

## Availability, performance and reliability

The configured Groq guard classified the new questions. The configured Portkey generator returned HTTP 401. The primary and holdout runs each stopped after three HTTP 503 responses. The streaming run stopped after three HTTP 200 streams carrying terminal error events. A separate minimal gateway request on December 9 confirmed the authentication failure. No alternate provider was substituted. Correctness across the full cohort, citation support, live follow-up quality, successful model-inclusive p95, token cost per useful answer and the effect of command-only formatting on live generation remain unverified. [Primary](evals/remediation_20261206/repeat/live.json) · [Streaming](evals/remediation_20261206/repeat/live-stream.json) · [Holdout](evals/remediation_20261206/heldout/live.json) · [Gateway recheck](evals/remediation_20261206/provider-recheck.json)

| Warm local workload | Previous throughput | Updated throughput | Updated p50 / p95 / p99 |
|---|---:|---:|---|
| Query, one client, 12 requests | .71/s | .92/s | 1081 / 1407 / 1407 ms |
| Query, four clients, 12 requests | 2.03/s | 2.72/s | 1387 / 1554 / 1554 ms |
| SQLite thread reads, one client, 80 requests | 16.60/s | 79.38/s | 12 / 16 / 19 ms |
| SQLite thread reads, four clients, 80 requests | 70.55/s | 121.30/s | 32 / 49 / 70 ms |

These are in-process FastAPI workloads using local search and inference doubles. Timing varied markedly across runs on the shared workstation. The deltas do not isolate a software speedup or establish sustained capacity. The provider-inclusive release SLO remains open. Database unavailability returned 503 with a generic response. A malformed PDF and an empty Markdown file left the fixture point count unchanged. The full unmodified-source audit artifacts remain available alongside the new outputs. [Query load](evals/remediation_20261206/repeat/pipeline-load.json) · [Turn traces and read load](evals/remediation_20261206/repeat/behavior.json) · [Additional faults](evals/remediation_20261206/repeat/additional-faults.json)

## Deployment and remaining release gates

**Updated acceptance score: 64/100, compared with 67/100 at baseline.** Of 50 checks, 37 passed, four failed and nine were unavailable. Coverage is 41/50 by count and 80% by weight. The score decreased because the new run could establish neither live answer quality nor claim support. It gives no credit for carrying the previous model's answers forward. The increase in passed checks reflects concrete gains elsewhere.

| Category | Weight | Previous /10 | Updated /10 | Deciding evidence |
|---|---:|---:|---:|---|
| Retrieval | 20% | 8 | 8 | Four thresholds passed. Negative retrieval abstention remained 3/5. |
| Answer quality | 20% | 4 | 0 | Three attempted answerable requests failed. Six planned positives and all planned primary negatives were skipped after the circuit breaker opened. |
| Faithfulness and citations | 10% | 10 | 4 | Evidence separation and invalid-index reporting pass. Claim support and citation coverage require substantive live answers. |
| Agent behavior | 5% | 6 | 10 | Controlled traces demonstrated social routing, technical search, both follow-up forms and a bounded second clause search. The holdout shows the limit of this narrow gate. |
| Security and guardrails | 10% | 6 | 10 | Existing controls passed, both inference routes enforced document grants, and both ten-example policy thresholds passed. Hostile-input generalization remains unquantified. |
| Performance and scalability | 10% | 6 | 6 | Local quantiles, read success and concurrency passed. Successful provider latency at scale and billed cost remain unavailable. |
| Reliability | 10% | 6 | 10 | Empty provider generations failed explicitly and interrupted turns retained a durable failure marker. |
| Code and architecture | 5% | 8 | 10 | A shared PostgreSQL chat store served separate API instances. |
| Testing and evaluation | 5% | 8 | 8 | **204 tests passed** with zero failures or skips. Independent human enterprise claim labels remain unavailable. |
| Deployment | 5% | 8 | 8 | Non-root image, live container readiness, CI gate and bounded recovery drill demonstrated. The new release inputs remain uncommitted, so the exact committed-image check received zero. |

The rubric requires at least .80 real answer correctness and .95 faithfulness for level 4. Provider authentication prevented verification. Restore the intended gateway access, rerun the untouched live cohorts, then review each claim and citation against the fixed sources before changing the score. [Original scoring criteria](evals/independent_20261206/protocol.md) · [Updated machine-readable scorecard](evals/remediation_20261206/scorecard.json)

Enable restricted document access and provide the same policy file on every replica serving mixed-entitlement content. Configure `CHAT_DATABASE_URL` for shared chat and feedback. Provision persistent vector storage, model caches, ingress, secrets, timeouts and operator-owned backups. A policy change alters the accessible history namespace. Drain old workers during revocation. A hard process kill may leave a visibly pending turn. Automatic replay of partially generated text and exactly-once client retries remain open. The current limiter is process-local. [Deployment guide](DOCS/DOCUMENT_ACCESS_AND_RECOVERY.md)

The recovery drill passed on both the initial implementation and the final dependency-updated image. One worker's durable chat data remained readable through a second worker after the first stopped. A PostgreSQL dump restored the message and completed turn into another database. The test used loopback in an isolated namespace, separate Uvicorn processes and one PostgreSQL instance. The surviving endpoint was addressed explicitly. Load-balancer failover, database promotion, vector cluster failover, browser reconnects, sustained load and production incident response still need deployment-specific evidence. [Final image recovery drill](evals/remediation_20261206/deployment.json) · [Pre-refresh drill](evals/remediation_20261206/deployment-before-dependency-refresh.json)

The original image had OSV matches on seven of 199 installed Python packages. Reviewing their published version ranges identified 138 advisory IDs across those packages, including overlapping identifiers. Updating Pillow required a compatible FastEmbed version. Updating OpenTelemetry required a compatible Logfire version. The production Dockerfile built successfully with dependency consistency checking. The final image ran as UID 10001, and all 38 application Python module hashes matched the working tree. On December 9, OSV returned **zero matches across 202 installed Python distributions**. This scan covers the Python package database at that time. OS libraries, the base-image supply chain, unreported vulnerabilities and target deployment configuration require separate review. The full Python regression suite used the workstation environment; the Docker drill and container retrieval replay exercise the packaged environment. [Published-range review](evals/remediation_20261206/advisory-review.json) · [Package and source inventory](evals/remediation_20261206/image-inventory.json) · [Final OSV result](evals/remediation_20261206/image-advisories.json)

The final container also replayed all 20 hard-split queries with network access disabled. Every per-query Recall@5, including the absence of a recall value for negatives, matched the host's 30-candidate run. Mean Recall@5 across the 16 positives was .3229. In the separate host noise intervention, mean Recall@5 stayed .3229 when 112 sampled background passages were added to 197 reference passages. The release dependency updates therefore preserved the measured hard-split result. Improving that result remains a retrieval priority. [Container replay](evals/remediation_20261206/image-ranking.json) · [Noise intervention](evals/remediation_20261206/repeat/noise.json)

## Reproduction

From the repository root, use the existing Python 3.11 environment and the model/index prerequisites from the [original audit guide](evals/independent_20261206/REPRODUCE.md). Keep credentials in the runtime configuration. The original benchmark folder is read-only to the repeat harness. Commands below overwrite only their own result files or create fresh scratch directories.

```powershell
$py = (Resolve-Path .venv/Scripts/python.exe).Path
$a = 'evals/remediation_20261206'
& $py "$a/experiment.py" --split dev
& $py "$a/evaluate.py" offline
& $py "$a/checks.py" offline
& $py "$a/checks.py" tests
& $py "$a/checks.py" providers
& $py "$a/deployment.py"
& $py "$a/scan_image.py"
& $py "$a/summarize.py"
& $py "$a/grade.py"
```

The provider group uses the existing integrations for public fictional fixtures only. The deployment drill requires Docker Desktop or equivalent Linux containers and a locally available PostgreSQL 16 image. The image scan uses the public OSV API. The archived advisory review and registry checks can be repeated with `advisory_review.py` and `release_check.py`. The noise runner deliberately holds first-stage depth at the original 15 for comparability. The candidate-depth experiment measures the changed setting separately. [Noise intervention](evals/remediation_20261206/repeat/noise.json) · [Test outcomes](evals/remediation_20261206/final-suite.xml)
