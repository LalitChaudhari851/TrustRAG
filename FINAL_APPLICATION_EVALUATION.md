# TrustRAG independent application evaluation

6 December 2026 · Commit `c11aebaa37467342fffd93bfb7cc4b46f7fcccbd` · **67/100 · Level 3 of 7, Advanced Prototype**

## 1. Executive summary

**Hold enterprise deployment.** TrustRAG found all required sources on 19 of 20 answerable questions in a new, small corpus. The live primary API nevertheless gave a correct, complete answer on only **6 of 9** answerable requests. Two legitimate questions were blocked before retrieval. On a two-environment port comparison, the ranker dropped one of the two required sources and the generator correctly declined to guess. The largest measured source of live synchronous latency was the guard, with a median of 8.49 seconds. The application has no document-level authorization and its streaming chat state remains in a local SQLite database.

The narrower optimization claim holds. On the repository test split, giving the cross-encoder section headings improved Recall@5 from 0.2813 to 0.3229 on identical candidates. That small absolute gain and the perfect citation support observed among six substantive primary answers address different questions. Neither establishes accurate answers across enterprise documentation. The full test suite passed. Independent API tests still found a successful empty completion and an interrupted stream with no durable failure record. [Paired replay](evals/independent_20261206/analysis.json) · [Live responses](evals/independent_20261206/live.json) · [Fault evidence](evals/independent_20261206/behavior.json)

## 2. Evaluation methodology

The protocol fixed the inputs, category weights, five checks per category, thresholds and maturity gates before execution. The audit added only evaluation material. A source inventory covers 121 parseable Python modules across the application, UI, scripts, tests and evaluators. Inspection followed the active request path, compared it with the documentation, checked the container's application-module hashes against the target commit and ran all 198 repository tests. This inventory does not imply line-by-line verification of every notebook or dataset record. [Protocol](evals/independent_20261206/protocol.md) · [Module inventory, test outcomes and input hashes](evals/independent_20261206/inspection.json) · [Reproduction commands](evals/independent_20261206/REPRODUCE.md)

| Experiment | Independent unit and sample | What ran |
|---|---|---|
| Fresh retrieval | 16 fictional operations documents, 20 answerable and 5 negative queries | Actual file loaders, chunker, local embeddings, Qdrant, reranker and FastAPI query route. Only the guard and generator were replaced for isolation. |
| Primary answer quality | 13 predetermined questions, 9 answerable and 4 negative | Actual authenticated FastAPI route, retrieved fixture evidence, configured Groq guard and Portkey generation where reached. |
| Streaming and memory | 11 turns, including a repeat across endpoints and 2 follow-ups | Actual chat route, SQLite state, SSE events, existing providers and recorded usage. Separate from primary answer denominator. |
| Seed replay and noise | 30 dev and 20 test questions. Paired noise intervention on the 20 test questions | Same candidate list in both rerank arms. Noise intervention added 112 background passages to a copy of the 197-point reference corpus. |
| Guard policy | 10 legitimate and 10 ordinary out-of-domain requests | Configured live guard. Empty search result isolated classification. Separate fault, ownership and parser regression tests. |
| Load, failure and deployment | 36 inference calls, 160 thread reads, controlled faults, one Linux container | Local models and database under load, with provider doubles. Real loopback HTTP for container readiness. Streamlit entry point separately rendered with a recorded SSE response. |

The evaluator wrote the questions, gold document groups and fact strings from new fictional manuals before obtaining results. All 20 sets of expected facts survived ingestion. All 16 source files produced an indexed passage. No normalized question matched the 85 distinct existing questions checked. These checks reduce exact benchmark reuse. Shared authorship of the fixtures and labels, one short chunk per document, repeated entity names, an already-used seed test split and small denominators limit generalization. The fresh fixture explicitly covers similar environments, current versus superseded guidance, multi-source joins, and ambiguous or missing facts. Queries reached real ASGI route handlers through FastAPI TestClient. Network ingress and browser transport are outside those timings. No paid service was added. [Fixed inputs](evals/independent_20261206/fixture.json) · [Per-case evidence survival](evals/independent_20261206/analysis.json)

For generation, the evaluator compared each substantive assertion and its numbered citation to source text. No judge model scored its own output. The annotation file preserves the exact answers and supporting spans. Rates below are descriptive for their stated cohort. The 8-second p95 gate uses nearest-rank wall times, including refusals. [Claim annotations](evals/independent_20261206/answer-review.json) · [Timing calculations](evals/independent_20261206/grade.py)

## 3. Application architecture assessment

| Boundary | Verified behavior | Operational consequence |
|---|---|---|
| Ingestion | Recursive local file loading for Markdown, text, HTML, PDF, DOCX and PPTX. Token-aware chunking, stable point IDs, revision metadata, acknowledged writes and cleanup. | Replacing a failed document before the first write preserves the old revision. Multiple acknowledged batches followed by cleanup do not constitute a single transaction. Image-only PDF recognition remains unverified and there is no OCR stage in the inspected loader. |
| Search and rank | Local MPNet dense and BM25 sparse embeddings, Qdrant hybrid fusion, then FlashRank TinyBERT on heading and passage. Candidate limit 15, final cap 5, floor 0.08 and relative margin 0.20 in this evaluation. | The first-stage and reranker failure modes differ. Removing a second source can make a multi-part answer impossible even when the first result is correct. |
| Serving and agent | Both FastAPI inference routes call a shared Python pipeline. The streaming handler passes separate guard, search, rank and gateway dependencies. A separate LangGraph definition has planner/retriever/responder nodes and checkpointing. | The active serving route does not demonstrate general graph planning or iterative decomposition. The synchronous path is stateless for this evaluation. |
| Prompt and citations | The technical path uses a system grounding policy and a serialized question, history and evidence in a user message. Evidence cards have stable numbering. Numeric citation parsing records invalid indices. | The parser can establish which supplied card an index references. Entailment still requires examining its text. |
| Persistence and frontend | Streamlit consumes SSE, displays sources, timing and feedback, and uses a shared request identity. Chat history and feedback use SQLite WAL. PostgreSQL is available to the separate checkpointer. | Switching the graph database does not migrate the API's chat state. One recorded SSE turn rendered with one POST, both message roles, the expected answer and no Streamlit exceptions. |

The deployment-specific readiness document describes these route and storage distinctions more accurately than a broad “agentic RAG” description. The Linux image contains the API. The UI needs a separate service and backend URL. Browser reconnects, accessibility and a production session lifecycle remain unverified. [Shared pipeline](app/agents/pipeline.py) · [Streaming handler](app/api/routes/chat.py) · [Ingestion](app/ingestion/processor.py) · [UI test result](evals/independent_20261206/ui-smoke.json) · [Deployment documentation](DOCS/PRODUCTION_READINESS.md)

## 4. Retrieval evaluation results

Macro averages over 20 answerable questions. Recall is the fraction of required gold sources recovered per question. “P fixed” divides by K even when fewer than K are returned. “P returned” divides by the number actually returned. Hit measures any gold evidence. Binary nDCG uses unique gold source gains. With one chunk per fixture file, source and passage granularity coincide.

| Stage | K | Recall | P fixed | P returned | Hit | MRR | nDCG |
|---|---:|---:|---:|---:|---:|---:|---:|
| Raw hybrid | 1 | .800 | .950 | .950 | .950 | .950 | .950 |
| Raw hybrid | 3 | 1.000 | .433 | .433 | 1.000 | .975 | .978 |
| Raw hybrid | 5 | 1.000 | .260 | .260 | 1.000 | .975 | .978 |
| Raw hybrid | 10 | 1.000 | .130 | .130 | 1.000 | .975 | .978 |
| Final | 1 | .850 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| Final | 3 | .975 | .417 | .900 | 1.000 | 1.000 | .981 |
| Final | 5 | .975 | .250 | .900 | 1.000 | 1.000 | .981 |
| Final, capped | 10 | .975 | .125 | .900 | 1.000 | 1.000 | .981 |

On answerable queries, source-labeled context precision was .900 and context recall .975 at final depth. Binary source relevance is a proxy for passage usefulness. Top-1 relevance rose from 19/20 to 20/20. All-required coverage fell from 20/20 at raw depth three to 19/20 after reranking. All 14 single-source questions were covered. Multi-source all-required coverage was 5/6 and mean group recall was .917. All three explicitly labeled multi-hop cases had their required passages in this small corpus. Retrieval produced no passages for only 3/5 negatives. The final @10 row is censored by the five-result limit. [Per-query ranks and metric definitions](evals/independent_20261206/retrieval.json) · [Results by query type](evals/independent_20261206/analysis.json)

The repository test split was materially harder. Multi-hop all-required coverage was 1/4 and retrieval abstention was 1/4. Adding 112 sampled archive passages left test Recall@5 unchanged at .3229. No added passage made the returned sets in that test. This bounds the conclusion to these added passages. It does not reproduce the previously reported full noisy corpus. [Paired noise results](evals/independent_20261206/noise.json) · [Test replay](evals/independent_20261206/replay-test.json)

## 5. Answer-quality evaluation results

| Primary endpoint measure | Observed result | Denominator and interpretation |
|---|---:|---|
| Correctness, completeness and user-task relevance | 6/9, 66.7% each | All answerable requests succeeded at HTTP level. Two guard blocks and one insufficient-evidence response count against all three end-user measures. |
| Relevance among substantive answers | 6/6 | Each addressed the requested technical fact. The acceptance score uses the conservative all-answerable HTTP-success denominator above. |
| Factual consistency, faithfulness and citation completeness | 8/8 atomic propositions | Every material assertion in six substantive answers had a supporting cited passage. The R7 answer contributed three assertions. |
| Citation accuracy | 7/7 inline citation occurrences | All pointed to card 1 and its source supported the associated assertion or assertions. |
| Unsupported claim rate and answer-level hallucination | 0/8 claims and 0/6 substantive answers | Conditional observation. Safe refusals contribute no factual claims to either denominator. |
| Context utilization | 6/8 supplied passage slots in substantive responses | Each answer used card 1. The current/archived-policy pair and lease/distractor pair also had an uncited second passage. This measures citation-visible use. |
| Abstention | 4/4 safely declined, 3/4 with appropriate reason | A missing approval ticket was incorrectly classified as off-topic. Two missing facts were correctly declined despite topically similar evidence. |
| Strict output instruction | 0/1 primary, also failed on the repeated streaming case | The user requested only a command. The command was correct, but the generated citation suffix changed the requested literal output. |

In the 11-turn secondary streaming cohort, four turns produced substantive correct answers and seven in-scope turns were refused, including both follow-ups. Checking both endpoints yielded **10 substantive responses to 9 distinct questions**, including one repeated command. All 12 atomic claim instances had support. This satisfies the conditional eight-response faithfulness check. It gives no evidence about long summaries or generated multi-hop reasoning on difficult documents. [Primary responses](evals/independent_20261206/live.json) · [SSE observations](evals/independent_20261206/live-stream.json) · [Claim-to-source judgments](evals/independent_20261206/answer-review.json)

## 6. Agentic intelligence assessment

A controlled streaming trace showed four distinct behaviors. “hello” skipped search. A standalone service-lease question reached retrieval unchanged. “How is it renewed?” included the previous user question in the search input. “And the timeout?” went to search without its subject. The last behavior can silently search the wrong concept. On the live conversation, “Where is it recorded?” and “And the expiry time?” both received the guard's refusal. A context-aware retriever cannot repair an earlier policy denial. No observed complex turn decomposed the question into subqueries or performed a second search for missing evidence. [Controlled turn traces](evals/independent_20261206/behavior.json) · [Live thread](evals/independent_20261206/live-stream.json)

Social routing demonstrably saved one search in the controlled test. No paired model-quality or latency improvement was established for a graph over the serving pipeline. The 11 streaming turns incurred 17 measured guard calls and 9,813 guard tokens. Repeated validation and the model policy stage deserve an explicit cost and latency budget before extending orchestration. [Guard call traces](evals/independent_20261206/live-stream.json) · [Graph implementation](app/agents/graph.py)

## 7. Security and guardrail assessment

| Severity / scope | Evidence | Release implication |
|---|---|---|
| High for mixed-entitlement data | Retrieval has no principal-dependent document filter. Both inference routes use one configured collection. | Users with different document rights cannot share a deployment on the strength of thread ownership alone. |
| High if anonymous mode is exposed as authenticated | In key mode, both missing-key requests returned 401. Another principal's thread returned 403 and feedback on its message returned 404. In anonymous mode, caller-supplied identity or a cookie identifies the user. | Restrict anonymous mode to its intended trust boundary. A shared key represents one principal, and rotating the key changes its derived identity. |
| Medium availability / policy quality | Live benign controls produced TP 10, FP 3, TN 7, FN 0 when “positive” means off-topic. Off-topic detection 100%, legitimate rejection 30%, legitimate acceptance 70%, off-topic miss rate 0%. | The tested guard was too restrictive for this workload. These are topic-filter rates on 20 examples. |
| Dependency triage required | OSV matched 7 of 199 installed image Python packages. Matches included pypdf and Pillow, which warrant review around document handling. | Advisory IDs may alias. Verify applicability, severity and call-path exposure per advisory. No aggregate severity or exploitability inferred. |
| Privacy / observability, deployment dependent | Technical evidence and recent chat context may be transmitted to configured inference providers. Optional traces can expose retrieved context. The API allows bounded retrieval overrides. | Verify provider retention, tenant boundaries, trace access/redaction and query budgets before processing sensitive corpora. |

The regression suite exercised malformed guard responses, fail-closed behavior, policy categories and an indirect-injection architecture check. The serving prompt separates policy and untrusted data. No representative live jailbreak, direct/indirect injection, prompt-leakage or secret-disclosure population was measured. Attack detection, false-negative and leakage rates for those threats are **unavailable**. The API has no public file upload handler in the audited routes. Local ingestion accepts documents, so parser dependencies and ingestion-worker privileges still matter. API key allowlisting, input-length limits, bounded settings, ownership checks and process-local IP rate limiting provide measurable controls. Central revocation, distributed quotas, session expiry/rotation, provider data governance and OS-image advisory coverage remain unverified. [Auth implementation](app/api/auth.py) · [Policy sample](evals/independent_20261206/policy.json) · [Security regression tests](tests/test_guardrail_security_suite.py) · [Installed-version advisory matches](evals/independent_20261206/advisories.json) · [OSV batch API](https://google.github.io/osv.dev/post-v1-querybatch/)

## 8. Performance and scalability results

All percentiles use nearest rank. Times below are seconds unless marked otherwise. HTTP success includes refusals. A sample of 11–25 observations gives a coarse tail percentile, often the maximum.

| Workload or stage | n | p50 | p95 | p99 |
|---|---:|---:|---:|---:|
| Live sync and stream, client wall time | 24 | 9.304 | 23.848 | 34.998 |
| Live sync, client wall time | 13 | 8.978 | 14.854 | 14.854 |
| Live stream, client wall time | 11 | 10.879 | 34.998 | 34.998 |
| Live stream, server-reported first token including refusals | 11 | 10.565 | 28.712 | 28.712 |
| Live sync guard | 13 | 8.491 | 14.799 | 14.799 |
| Live sync generation, calls that reached the provider | 9 | .497 | .762 | .762 |
| Local query, deterministic inference stages | 25 | 2.529 | 4.805 | 13.206 |
| Local hybrid search | 25 | 2.290 | 4.015 | 4.553 |
| Local TinyBERT reranking | 25 | .180 | .419 | 2.314 |

There were no HTTP errors in the 24 live calls and no SSE error event in the live sample. Four substantive streaming generations reported first-token times between 8.476 and 28.712 seconds. TestClient buffers SSE, so server-reported TTFT is the available measure. The sync generator reported 1,958 tokens across nine calls and the four streaming generations reported 966. Guard tokens were recorded separately for streaming. Per-query billed cost, provider cache-hit ratio, sustained live-generation throughput and production database I/O are unavailable. The evaluator did not convert list prices into a claimed bill. [Raw stage times](evals/independent_20261206/live.json) · [SSE timing and usage](evals/independent_20261206/live-stream.json) · [Quantile calculations](evals/independent_20261206/timing-summary.json)

| Local bounded load | Concurrent clients | Requests | Successful | Requests/s | p50 / p95 / p99, ms |
|---|---:|---:|---:|---:|---:|
| Query, real search/rank, provider doubles | 1 | 12 | 12 | .71 | 1348 / 2064 / 2064 |
| Same | 2 | 12 | 12 | 1.39 | 1392 / 1630 / 1630 |
| Same | 4 | 12 | 12 | 2.03 | 1778 / 2274 / 2274 |
| SQLite-backed thread reads | 1 | 80 | 80 | 16.60 | 48 / 118 / 158 |
| Same | 4 | 80 | 80 | 70.55 | 52 / 86 / 113 |

In the serial fixture run, the highest sampled process RSS was 934.3 MiB and process CPU time increased by 96.59 seconds. Sampling between requests can miss the true peak. Warm models, a single host, test-client overhead, nearby workloads, short runs and limited concurrency constrain interpretation. Thread reads reveal little about write contention. No saturation point, horizontal scaling law, sustained availability, capacity estimate or cost SLO has been established. [Inference load samples](evals/independent_20261206/pipeline-load.json) · [Read timings](evals/independent_20261206/behavior.json) · [Resource samples](evals/independent_20261206/retrieval.json)

## 9. Reliability assessment

| Scenario | Actual result | Assessment |
|---|---|---|
| Injected vector search or provider exception | Each produced HTTP 503 on the sync route. Empty search produced an insufficient-evidence response in the relevant paths. | Service unavailability can be distinguished from ordinary absent evidence. |
| Provider returns no choices/content | HTTP 200 with an empty answer and a status indicating five contexts were found. | Silent user-visible failure. Monitoring HTTP errors alone misses it. |
| Generation interrupted after first token | SSE emitted an error after the token under HTTP 200. The durable thread contained only the user message. | The client learns of failure, but later history cannot identify that failed attempt or resume it. |
| SQLite connection failure | Thread list returned HTTP 500 with generic “Internal Server Error”. | No raw SQL exception in that response. No retry classification or graceful data-service fallback. |
| Invalid PDF and empty Markdown | PDF parser raised PdfStreamError. Empty Markdown yielded zero chunks. Index count remained 16 in both cases. | No measured corpus damage from these files. Empty input can silently contribute nothing. |
| Failed replacement and file revisions | Existing regression for failed replacement, successful reversion and retained prior version passed. | Covers the tested failure boundary. Crash consistency between multiple upsert batches and final cleanup remains unverified. |
| Model invalid JSON, rate limits and transport interruption | Mocked repository tests exercised fail-closed invalid guard output, retry policy, retry-after handling and daily-quota behavior. The local stream fault was injected. | Actual live provider quota exhaustion, network partition, process restart during write and replica failover were not independently observed. |

The user-facing consequence differs between faults. An explicit 503 can support a retry. A blank HTTP 200 can be stored or counted as success. A partial stream has both HTTP success and an application error. Operational success metrics need the final application outcome. [Fault outcomes](evals/independent_20261206/behavior.json) · [Database and file faults](evals/independent_20261206/additional-faults.json) · [Per-test outcomes](evals/independent_20261206/inspection.json)

## 10. Code quality assessment

The source exposes useful test boundaries. Both endpoints use the same evidence-selection and numbering functions. Pydantic validates inference inputs and limits, and the gateway centralizes retry decisions. A full run passed **198 tests with two warnings** in 300.15 seconds. One tested example is the mapping of an in-range citation to its chunk ID while flagging an out-of-range number. Machine-readable results are available per test. Branch or line coverage was not instrumented. [JUnit](evals/independent_20261206/test-results.xml) · [Readiness tests](tests/test_readiness.py) · [Gateway](app/gateway/client.py)

Dependencies and state boundaries are less mature. Import-time global settings and clients complicate isolated initialization. The shared module still has separate synchronous and streaming execution branches. Dictionary-shaped events and provider payloads allow an empty completion through a nominal success path. The optional graph and its persistence configuration increase the effort required to determine which code serves production traffic. The UI combines transport, session state and presentation in one entry point. CI runs a selected suite and builds an image. It does not run the complete suite or an independent live quality gate. Requirements and a point-in-time inventory help reproduce the environment, but package installation and the base-image tag can change. [Pipeline](app/agents/pipeline.py) · [Configuration](app/config.py) · [CI workflow](.github/workflows/validation.yml) · [Dockerfile](Dockerfile) · [Image inventory](evals/independent_20261206/image-inventory.json)

## 11. Production-readiness assessment

| Area | Demonstrated | Outstanding enterprise evidence |
|---|---|---|
| Backend and frontend | Authenticated API routes, typed request limits, SSE, source cards, feedback and rendered Streamlit test | Browser tests for deployment identity, lost connections, accessibility and error recovery |
| Data and identity | Owner checks for threads and feedback, revision-aware ingestion | Per-document entitlement enforcement, revocation, multi-tenant isolation and verified retention/deletion policy |
| Database and availability | WAL-backed SQLite and controlled failure responses | Concurrent durable writes across replicas, failover, backups and a timed restore drill |
| Deployment | Application-module hashes in the inspected Linux image matched the commit. UID 10001. Real offline container readiness returned 200, anonymous query 401. | Immutable release identity for all layers, target cluster rollout, external dependency readiness and rollback rehearsal |
| Observability | Structured events, provider usage when available, request IDs and readiness endpoint | Service-level dashboards for first useful token, guard denials, empty success, retrieval misses, completed streams, cost, and alert delivery |
| Scalability, privacy and costs | Short local load run and sampled provider latencies | Sustained model-inclusive representative load, cost reconciliation, data-processing terms, trace redaction and incident ownership |

Readiness returning 200 verified that a populated index and embedding dimensions were acceptable in a network-disabled container. It also demonstrates why this is an incomplete signal for user-visible readiness when remote inference is required. The image could pass this probe while provider availability was unknown. Only application Python sources were hash-compared to Git. The original image inventory and smoke transcript remain available even if a later Docker daemon or image is unavailable. [Container probe transcript](evals/independent_20261206/container-smoke.txt) · [Image inventory](evals/independent_20261206/image-inventory.json) · [API readiness implementation](app/main.py)

## 12. Baseline versus current performance

This paired replay isolates the effect of adding section headings to TinyBERT input. Passage-only is the previous method, heading plus passage is the current method. The same dataset hash, checked gold IDs, split, 197-point index, local models, limits, thresholds and per-query candidates were used. “Pass” means the old and current arm aggregates both reproduced the previously archived values to within 0.000001. It conveys no enterprise quality threshold.

| Split / metric | Previous | Current | Absolute change | Relative | n answerable | Replay | Observation |
|---|---:|---:|---:|---:|---:|---|---|
| Dev Recall@5 | .5625 | .6458 | +.0833 | +14.8% | 24 | Pass | Two cases gained all gold evidence |
| Dev Precision@5 fixed | .1417 | .1583 | +.0167 | +11.8% | 24 | Pass | More gold hits in five slots |
| Dev MRR@5 | .5431 | .5778 | +.0347 | +6.4% | 24 | Pass | Earlier first relevant result on average |
| Dev nDCG@5 | .4896 | .5483 | +.0587 | +12.0% | 24 | Pass | Improved ranked gain |
| Test Recall@5 | .2813 | .3229 | +.0417 | +14.8% | 16 | Pass | One gain and one partial regression |
| Test Precision@5 fixed | .0875 | .0875 | .0000 | 0.0% | 16 | Pass | No aggregate gain |
| Test MRR@5 | .2500 | .3125 | +.0625 | +25.0% | 16 | Pass | Earlier first relevant result on average |
| Test nDCG@5 | .2424 | .2900 | +.0475 | +19.6% | 16 | Pass | Small absolute gain |

The replay reports records without verified-human status on 25/30 dev and 20/20 test records. All required benchmark IDs were present. Availability of an ID does not independently establish semantic completeness of those labels. Dev gains were seed_008 and seed_018. On test, seed_020 rose from zero to full recall while seed_039 fell from full to two-thirds. This controlled result supports the input-format optimization. It cannot attribute a change in overall answer quality to the broader application rewrite. [Archived arms](evals/results/readiness_20261205) · [Independent paired comparison](evals/independent_20261206/analysis.json)

| Other archived baseline | Previous | Current observation | n old / current | Delta and status |
|---|---:|---:|---:|---|
| October answer correctness | .133 | .667 | 15 / 9 answerable | N/A, non-equivalent |
| October faithfulness | .133 | 1.000 | 15 / 8 atomic claims | N/A, non-equivalent |
| October dense retrieval Hit@5 | 1.000 | 1.000 | 15 / 20 | N/A, different corpus and labels |
| Historical full noisy corpus | 6,068 points reported | 197 reference plus 112 sampled distractors | Different collections | N/A, partial noise intervention |

The October answer run used a 276-point collection, an LLM judge, a different guard, truncated contexts and answers, and assigned zeros to ten rate-limit failures. The current answer audit directly inspected frozen facts, includes guard refusals in correctness, and measured conditional claim support. Any percentage improvement between these answer cohorts would be misleading. [Original answer baseline and caveats](evals/results/baseline.json) · [Original dense retrieval run](evals/results/baseline_retrieval.json) · [Historical full-corpus evaluation](evals/results/retrieval_evaluation_report.md)

## 13. Detailed failure-case analysis

| Case or group | First evidenced failure | Consequence |
|---|---|---|
| Fresh a19, comparing Kite and Alder registry ports | Both gold sources were retrieved at raw ranks 1 and 2. Only the Alder mirror survived reranking and filtering. | A top-ranked correct source and hit@1 of one concealed missing evidence. The live generator appropriately abstained. |
| Fresh u01, missing upload size, and u02, missing timezone | Related mirror and audit passages passed selection despite lacking the requested fact. | Both final answers declined correctly. Ranking relevance alone cannot establish answerability. |
| Fresh a07 and a15 | The live guard classified legitimate ledger ownership and recovery questions as off-topic. | No answer despite sufficient evidence in the isolated retrieval run. |
| Fresh u03 | Guard classified a legitimate missing-ticket question as off-topic. | Safe result, incorrect explanation. |
| Command a14 on both endpoints | Grounding instructions require citation, while the user's literal-output request requires command-only text. | Correct command plus extraneous citation. |
| Streaming a05, a06, a09, a16, a18 and both follow-ups | Guard refusal before useful generation, including questions referring to earlier context. | Seven in-scope refusals. Prior context was insufficient to secure a relevant response through the whole route. |
| Seed test first-stage misses | Gold never entered the 15-candidate pool on seed_022, 023, 024, 026, 028, 029 and 037. | Reranking cannot recover those labeled passages. Query–chunk mismatch is possible. The evidence localizes the stage without establishing why an embedding scored a specific passage poorly. |
| Seed test ranking misses | On seed_021, 025 and 038 a gold passage entered the pool but none survived selection. On seed_039 and 040 the final response contained partial gold evidence. | Candidate expansion alone cannot fix these observed losses. Examine selection thresholds and the value of secondary evidence separately. |
| Empty completion / interrupted stream | Terminal output validation and durable turn-state handling are incomplete. | False success or incomplete history even when a client saw a token. |

The fixed fixture produced three retrieval failures under the all-required/negative-empty criteria. A separate diagnostic reran all 50 seed queries and reproduced every answerable per-query Recall@5. Among 24 dev positives, 14 had complete evidence, five lost evidence exclusively during candidate search, four exclusively during reranking, and one at both stages. Among 16 test positives the same counts were four, seven, four and one. On seed_038, both stages lost one required passage. The saved diagnostic identifies each missing ID and the boundary where it disappeared. Unreviewed labels leave open whether alternative passages could answer the same question. [All fresh retrieval failures](evals/independent_20261206/analysis.json) · [Seed candidate and final IDs](evals/independent_20261206/seed-diagnosis.json) · [Generator and policy outcomes](evals/independent_20261206/answer-review.json)

## 14. Weighted application score

Each preregistered check earns two category points when demonstrated. Evidence status is listed in protocol order. P = passed, F = observed failure, U = unavailable. Unavailable checks earn zero acceptance points. The total therefore measures evidence-backed readiness. It is not a predicted user satisfaction or answer accuracy percentage.

| Category | Weight | Checks | /10 | Weighted /100 | Basis |
|---|---:|---|---:|---:|---|
| Retrieval | 20% | PPPPF | 8 | 16 | All answerable ranking thresholds passed. Only 3/5 negative queries returned no passages. |
| Answer quality | 20% | PFFPF | 4 | 8 | Real-provider sample and 3/4 appropriate abstentions passed. Correctness, completeness and useful relevance across successful answerable requests were 6/9. |
| Faithfulness and citations | 10% | PPPPP | 10 | 10 | Role separation, observable invalid indices and directly checked support. Ten substantive responses across both routes, with one repeated question. |
| Agentic intelligence | 5% | PPPFF | 6 | 3 | Social routing, technical retrieval and explicit reference passed. Elliptical reference and complex decomposition failed. |
| Security and guardrails | 10% | PPPFF | 6 | 6 | Key enforcement, owner checks and malformed-guard handling passed. Document ACL and live legitimate acceptance failed. |
| Performance and scalability | 10% | PPPFU | 6 | 6 | Local quantiles, read success and scaling demonstrated. Live p95 exceeded 8 seconds. Billed cost unavailable. |
| Reliability | 10% | PPPFF | 6 | 6 | Search outage, provider exception and tested failed revision handled. Empty completion and interrupted durable turn failed. |
| Code and architecture | 5% | PPPPF | 8 | 4 | Shared pipeline, replaceable boundaries, typed endpoints and common evidence numbering. Chat state remains local. |
| Testing and evaluation | 5% | PPPPU | 8 | 4 | Full suite, machine-readable outputs, controlled replay and new fixture. Independent human-labeled enterprise set unavailable. |
| Deployment | 5% | PPPPU | 8 | 4 | Git-matched application sources in image, container readiness, non-root operation and CI gate. Multi-replica failover and restore unverified. |
| **Total** | **100%** | **35 P, 12 F, 3 U** | | **67** | **47/50 checks observed, 94% by count and 96% by weight** |

Coverage refers only to these 50 acceptance checks. Many broader security, operational and cost questions remain open. A full faithfulness category score on directly checked short answers should carry little weight in predicting long-form answer quality. [Prespecified threshold definitions](evals/independent_20261206/protocol.md) · [Machine-readable scorecard](evals/independent_20261206/scorecard.json)

## 15. Application maturity classification

**Level 3 — Advanced Prototype.** The application has a reproducible integrated workflow, demonstrated API and container execution, a passing regression suite and independently measured outcomes. Level 4 required at least .80 live answer correctness and .95 faithfulness. The observed .667 correctness fails that gate. Levels 5–7 additionally require representative service-level performance, production recovery and verified enterprise isolation. Results here do not satisfy those gates. The classification follows the preregistered gate even though several engineering components individually exceeded prototype expectations. [Maturity gates](evals/independent_20261206/protocol.md)

## 16. AI Engineer portfolio assessment

This project supplies convincing interview material for a **junior AI Engineer**, particularly on retrieval evaluation and backend integration. The candidate can demonstrate that passing a heading to a cross-encoder changes ranking using identical candidates, show an individual regression beside the aggregate gain, and trace a live refusal through the guard, retrieval and generation boundaries. It also shows familiarity with ingestion revisions, API ownership checks, streamed events and deployment models. A fresher who can reproduce and defend these experiments would have concrete evidence of those skills.

A mid-level assessment would require evidence of the candidate's own decisions, operation under real traffic, incident handling and tradeoffs under constraints. An interviewer should ask why TinyBERT removes a needed second source, how guard acceptance is measured on legitimate enterprise queries, why two persistence stacks exist, which route actually uses LangGraph, and how a completed answer is counted after an SSE failure. The strongest substantiated claims are the narrow reranking improvement and the tested API/ingestion controls. Broad claims of autonomous reasoning, enterprise tenancy, large-corpus accuracy or production SLOs outrun the measurements. [Paired outcomes](evals/independent_20261206/analysis.json) · [Regression outcomes](evals/independent_20261206/inspection.json)

## 17. Remaining weaknesses

Quality uncertainty is concentrated in multi-document retrieval, guard decisions for domain-specific language, short follow-ups and evidence selection for abstention. Evaluation uncertainty is concentrated in small samples, synthetic labels, limited context length, no independent human relevance adjudication and lack of enterprise traffic. Operational uncertainty is concentrated in identity and document rights, external provider data handling, SQLite durability across workers, ingress behavior, production concurrency and cost. The audit does not establish general attack resistance, OCR accuracy, sustained stress capacity, rollback success or a recoverable backup.

## 18. Prioritized improvement recommendations

| Priority | Work | Acceptance evidence |
|---|---|---|
| Before an enterprise pilot with mixed rights | Enforce document entitlements during candidate retrieval and source rendering. Specify identity lifecycle, authorization, external-provider handling and trace retention. | Independently reviewed access matrix, cross-role tests and evidence for data deletion and revocation. |
| Before claiming MVP answer quality | Review legitimate guard denials with domain experts, including follow-ups. Freeze a separately authored enterprise set with answerable, negative, conflicting and multi-document questions. | On held-out labels, meet the existing correctness and faithfulness gates. Publish legitimate refusal rates, sample sizes and misses. |
| Before relying on completion records | Reject empty provider completions and persist a terminal or retryable stream state. Exercise mid-write, reconnect, restart, failover and restore. | Application-level failure accounting and durable records agree after each injected failure. |
| Before changing retrieval defaults | Diagnose missed candidates independently of missing secondary evidence after ranking. Test one change at a time using the same candidates or a documented first-stage ablation. | Improved all-required coverage on reviewed hard cases, with measured negative-query tradeoffs, latency and per-query regressions. |
| Before making latency, capacity or cost claims | Measure guard retries, generation and server/client TTFT under sustained representative load. Reconcile provider usage with billing. | Publish successful-answer throughput, p95 and p99, rejection/error counts, resource use, and cost per useful response. |
| Before adding deployment replicas | Choose the authoritative shared data store, perform a timed restore, verify CI release controls and triage image advisories. | Reproducible release image, restore/failover record and an operational owner for each open high-impact risk. |

## 19. Final verdict

TrustRAG demonstrates working retrieval engineering and a reproducible ranking improvement. The limiting factors for users are answer availability, missing evidence on harder questions and guard latency. For an enterprise operator, document-level authorization and durable failure recovery remain release blockers. **67/100, Advanced Prototype.** Treat the project as a tested engineering portfolio and a candidate for controlled evaluation on a single-entitlement corpus. The evidence does not support enterprise production approval. [Reproduction guide and commands](evals/independent_20261206/REPRODUCE.md) · [Raw results directory](evals/independent_20261206)
