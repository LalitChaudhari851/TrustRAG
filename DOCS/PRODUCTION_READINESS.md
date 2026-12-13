# TrustRAG engineering assessment

This assessment records the December 6 baseline. For subsequent deployment changes and validation, see [document access and recovery](DOCUMENT_ACCESS_AND_RECOVERY.md) and the [remediation evaluation](../OPTIMIZATION_AND_READINESS.md).

**Release decision, 6 December 2026.** The changes support an authenticated, single-instance pilot for users cleared to read one shared collection. The retrieval improvement survived the repository's test split. Low multi-hop coverage, frequent retrieval on unanswerable questions, and missing live answer-quality measurements still preclude an enterprise-wide release.

## System assessment and implementation order

The FastAPI routes call a shared Python pipeline. The streaming route owns conversational history in SQLite. A separate LangGraph workflow has a checkpointer. Switching that checkpointer to PostgreSQL does not move streaming chat or feedback off SQLite. The generator and guard use configured external providers. The development workstation had a 197-point local index, while an older report described 6,068 points including distractors. Previously measured scores and costs therefore cannot serve as a direct deployment baseline.

| Priority | Finding and cause | Implemented decision |
|---|---|---|
| 1. Access control | An empty API-key allowlist accepted arbitrary supplied keys. The OIDC stub treated unverified tokens as identities. The legacy query route omitted authentication. Feedback accepted arbitrary message IDs. | Validate the authentication configuration, enforce API keys on both inference routes, disable unsupported modes, and insert feedback only for an assistant message owned by the caller. The container defaults to API-key mode. |
| 2. Index reliability | Ingestion opened two clients against the same embedded database. It deleted the old document before embedding its replacement. A historical file hash could also suppress re-indexing after a document reverted to an earlier version. | Share the process client. Validate embedding counts before writing. Use stable IDs, revision metadata and acknowledged upserts, then delete obsolete revisions. Serialize local indexers with a file lock and replace the completion manifest atomically. |
| 3. Retrieval quality | The section-aware parser retained headings, but the cross-encoder saw only passage text. Some short technical passages lost the subject established by their heading. | Give TinyBERT the heading and passage during scoring. Keep the original passage for display, citation and evaluation. Preserve the existing candidate limit, score floor and relative margin. |
| 4. Grounding and conversation | Both inference paths duplicated evidence selection and formatting. Instructions and retrieved text shared the same message role. Streaming loaded and parsed an entire thread to use six messages. | Share evidence selection and numbering. Put grounding instructions in the system message and serialize evidence, history and the question as data. Use bounded history and include the prior user turn for explicit follow-up references. Map numeric citations to supplied chunk IDs and flag out-of-range references. |
| 5. Failure handling and operations | Search failures could appear as an empty result. Reranker outages could bypass the configured score thresholds. The UI could retry a partly executed stream through a second route. Word counts were displayed as token usage. | Surface retrieval failures, require successful reranking in reranked modes, and restrict UI fallback to unsupported endpoints. Return available provider generation usage and leave missing measurements empty. Add an index-readiness probe, a non-root API image and a CI validation workflow. |

Other changes include Markdown and nested-directory ingestion, source-relative paths, case-independent file extensions, bounded query sizes, typed evaluation overrides, narrower default CORS origins, and an IP-based rate-limit key. The UI uses the same identity for chat, deletion, and feedback. A failed server-side delete now leaves the local conversation available. FastAPI documents how explicit CORS origins interact with credentialed clients. [FastAPI CORS documentation](https://fastapi.tiangolo.com/tutorial/cors/)

## Baseline and controlled retrieval experiment

The starting revision was `b5125ec` plus an existing working-tree change to Qdrant initialization. The full pre-change suite stopped during collection because the second embedded client could not acquire the storage lock. With that module excluded, 184 tests passed. The final full suite passed **198 tests**. The two warnings concerned an upstream deprecation and the behavior of payload indexes in embedded Qdrant.

The paired experiment used a snapshot of the local `enterprise_rag_v2` index, the seed dataset's original splits, local MPNet embeddings, sparse BM25, hybrid reciprocal-rank fusion and TinyBERT. Both arms received the same 15 candidates per query. Both returned up to five passages with floor 0.08 and relative margin 0.20. The runner warmed up the reranker and alternated arm order. All 28 development and 18 test evidence IDs checked were present. The dataset SHA-256 and per-query outputs are in the result files. All 50 records still have unverified synthetic labels. The test split has also appeared in historical repository experiments.

| Split and input to TinyBERT | Recall@5 | Precision@5, fixed denominator | MRR@5 | nDCG@5 | Median reranking |
|---|---:|---:|---:|---:|---:|
| Development, passage | 0.5625 | 0.1417 | 0.5431 | 0.4896 | 345.6 ms |
| Development, heading + passage | 0.6458 | 0.1583 | 0.5778 | 0.5483 | 376.0 ms |
| Test, passage | 0.2812 | 0.0875 | 0.2500 | 0.2424 | 240.8 ms |
| Test, heading + passage | 0.3229 | 0.0875 | 0.3125 | 0.2900 | 245.0 ms |

The development split had 24 answerable and six unanswerable queries. The test split had 16 and four respectively. Two development queries gained labeled evidence. On test, `seed_020` moved from zero to full recall and `seed_039` fell from full recall to two-thirds. All-required multi-hop coverage remained 1/6 on development and 1/4 on test. Reranking returned no passages on 3/6 development and 1/4 test unanswerables in both arms. These are retrieval observations. A generator can still abstain when given irrelevant passages. [Development results](../evals/results/readiness_20261205/dev.json) · [Test results](../evals/results/readiness_20261205/test.json)

A separate first-stage comparison on the same index measured dense-only Recall@5 of 0.6597 on development and 0.3333 on test. Raw hybrid retrieval reached 0.7431 and 0.3750, respectively, and returned passages for every unanswerable question. We retained the reranker as the default for its ability to reject weak evidence. A 197-point reference corpus with no background documents cannot establish the best architecture for a noisy production collection. The evaluation runner now checks evidence IDs and reports actual corpus counts. The archived full-corpus measurements remain useful for comparison. [Historical retrieval report](../evals/results/retrieval_evaluation_report.md)

## Application, latency and cost validation

| Check | Observed result | Scope |
|---|---|---|
| Application smoke test | FastAPI started, index readiness passed, two streaming turns produced stable source references, four messages persisted, feedback succeeded and anonymous access to the authenticated synchronous route was denied. | Real local hybrid retrieval and SQLite. Guard and generator were deterministic local fixtures. |
| Container and host | Docker built `trustrag:readiness-20261205`. The Linux image ran as a non-root user, returned HTTP 200 from `/ready` and HTTP 401 for an unauthenticated query. Both the Windows API readiness probe and Streamlit health probe returned HTTP 200 on 6 December. | Container networking was disabled. Its encoder and index came from read-only fixture mounts. The build emitted a heuristic warning about the name `AUTH_MODE`. Its image value is the mode name `apikey`. Credentials are supplied at runtime. The GitHub Actions workflow has not run on a hosted runner. |
| History read | Median 217.531 ms for the full-detail read and 42.502 ms for the bounded query over 40 alternating trials on a synthetic 2,000-message thread. | One Windows host. This measures reading conversation history only. |
| Concurrent persistence | Eight concurrent writers completed 80 writes in 4.762 seconds. Each of eight owners retained all ten messages. | SQLite component check. Concurrent inference, same-thread turn ordering, sustained load and p95 service latency need separate tests. |
| Guard and citation behavior | Regression tests exercised blocked-path short-circuiting, malformed guard output, evidence placement, stable identifiers, citation-number mapping, input validation and owner-only feedback. | Numeric reference validity does not establish that a claim follows from its citation. Live guard accuracy, answer correctness, completeness, citation entailment and hallucination rate remain unmeasured in this run. |
| Cost | The heading-aware reranker and deterministic follow-up expansion add zero generation calls. The paired retrieval runs used local models. | No new paid service. Actual guard and generator tokens, billed cost, cache savings and whole-request latency require approved provider traffic. |

Automatic approval review rejected a hosted generation comparison because the requests could transmit internal corpus passages and an approval-code question to external inference providers. The local evidence and smoke tests above avoid that transfer. Prior answer-grading artifacts include question-specific heuristics, and older development guard scores exclude infrastructure failures. Use independently reviewed labels and retain failures in service-level denominators before setting a contractual target. [Prior paired answer evaluation](../evals/results/validation_margin_020_vs_050_20261026_234441_9068/summary.md) · [Human review status](../evals/results/golden_dataset_freeze_readiness_v2.md)

## Deployment and reproduction

1. Set `AUTH_MODE=apikey` and supply a high-entropy API key per principal in `API_KEYS` via the deployment secret store. Serve the application behind HTTPS. A shared key gives its holders the same identity. The trusted local demo supports `AUTH_MODE=none` and client-provided identity hints.
2. Point `QDRANT_CLUSTER_ENDPOINT` and `QDRANT_COLLECTION` at an index all principals may read. Pin `EMBEDDING_BACKEND` and its model to the index build. The local reference index uses the 768-dimensional MPNet encoder. Provision the model, BM25 snapshot and FlashRank cache before operating offline. Set `BM25_MODEL_PATH` and `FLASHRANK_CACHE_DIR` when using staged files.
3. Run ingestion with `python -m app.ingestion.processor DATA`. Use a Qdrant server when serving and indexing concurrently. During a multi-batch in-place replacement, readers can briefly see both revisions. Multiple ingestion hosts require orchestration or versioned collections with an alias switch.
4. Build with `docker build -t trustrag-api .`. Supply runtime secrets, mount persistent storage at `/app/state` writable by UID 10001, and mount model caches or provision model downloads. The image exposes FastAPI on port 8080. For example, after configuring a private runtime environment file, run `docker run --env-file .env.runtime -p 127.0.0.1:8080:8080 -v trustrag-state:/app/state trustrag-api`. Configure `BACKEND_URL` for the separately launched Streamlit client. The host quick start uses port 8000.
5. Check `GET /ready` for a nonempty index compatible with the dense encoder. The root endpoint checks liveness. External model behavior requires its own smoke test. Keep LangSmith tracing off until data retention and disclosure are approved. A Logfire token configures a separate tracing destination.
6. Run `python -m pytest -q` in an isolated test environment. For the paired experiment, set the benchmark index and encoder, then run the following for each split. Use a separate index snapshot when the API holds an embedded index open.

```powershell
python -m evals.scripts.compare_rerank_inputs --split dev --output scratch/recheck/dev.json
python -m evals.scripts.compare_rerank_inputs --split test --output scratch/recheck/test.json
```

## Remaining release gates

| Gate | Evidence needed |
|---|---|
| Corpus and tenancy | Enforce per-document ACLs before serving users with different corpus entitlements, or isolate them in separate deployments and collections. Exercise key rotation, retention, backups, restore, and tenant separation. OIDC requires a verified identity integration. |
| Retrieval and generation | Add independently annotated enterprise and multi-turn queries, a representative distractor corpus, conflicting documents, scanned files and context-level injection cases. Score claim support, citation accuracy, factual completeness and abstention independently. Investigate the lost evidence on `seed_039`. |
| Service reliability | Exercise live provider quotas, timeouts and interrupted streams. Establish end-to-end p50/p95/p99, successful-request rate, budget per successful answer and concurrency limits. Enforce distributed quotas and migrate chat persistence before enabling multiple replicas. |
| Operations | Validate the image in the target cluster with real secrets management, provisioned models, ingress and shared storage. Exercise restart, rollback and restore. Review sensitive tracing and provider retention before admitting enterprise documents. |

## Changed components

The retrieval and ingestion changes are in `app/services/retrieval/` and `app/ingestion/processor.py`. Serving, evidence formatting and storage changes are in `app/main.py`, `app/api/`, `app/config.py`, `app/agents/pipeline.py`, `app/agents/persistence.py`, `app/models/` and `ui/app.py`. The benchmark runner, paired experiment, per-query results and regression tests are under `evals/` and `tests/`. Container inputs, runtime requirements, CI, configuration examples and local deployment instructions were updated alongside the code. [Paired benchmark runner](../evals/scripts/compare_rerank_inputs.py) · [Readiness regression tests](../tests/test_readiness.py) · [CI workflow](../.github/workflows/validation.yml)
