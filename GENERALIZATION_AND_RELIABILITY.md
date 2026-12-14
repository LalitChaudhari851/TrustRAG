# TrustRAG generalization and reliability assessment

14 December 2026 · Local candidate based on [8b47719](https://github.com/LalitChaudhari851/TrustRAG/commit/8b477194d80d9d6914a8b0773ab7ef434f427c21)

## Decision

**Hold production deployment. Level 4 of 7, MVP Ready under the original rubric.** The score remains **92/100**. The fresh Atlas evaluation improved from 52 to 60 completed tasks out of 64. The candidate missed eight release checks, and five additional requirements lack evidence. A verified container scan still blocks promotion.

The selector now connects named references across sources already present in a search. That fixed six previously incomplete Atlas evidence sets. Two target documents were absent from the initial 30 hits. Long manuals still crowd out short records. The new rule can also link unrelated documents. In the earlier Oriole regression, one such link displaced a correct source. The provider still sometimes rejects requests or returns an incorrect policy decision.

[Decision data](evals/generalization_20261213/decision.json) · [Raw results and scripts](evals/generalization_20261213/) · [Previous assessment](FINAL_PRODUCTION_RELEASE.md) · [Serving contract](DOCS/RETRIEVAL_AND_SAFETY.md)

### Fresh Atlas results

| Measure | Git baseline | Candidate | Target | Result |
|---|---:|---:|---:|---|
| Tasks completed | 52/64 (81.25%) | 60/64 (93.75%) | ≥95% | Miss |
| Correct and complete answers | 45/55 | 52/55 (94.55%) | ≥95% | Miss |
| Relevant answers covering the requested facts | 45/55 | 52/55 (94.55%) | ≥95% | Miss |
| Final source recall@5 | 92.73% | 98.18% | ≥95% | Pass on synthetic labels |
| Multi-source answers | 6/15 | 13/15 (86.67%) | ≥90% | Miss |
| Indirect relationships | 3/11 | 9/11 (81.82%) | ≥90% | Miss |
| Evidence-based negative handling | 7/9 | 8/9 (88.89%) | ≥95% | Miss |
| Strict claim support | 64/65 | 79/79 (100%) | ≥99% | Pass on sample |
| Accurate inline references | 54/56 | 69/70 (98.57%) | ≥99% | Miss |
| Claims with citation coverage | 64/65 | 78/79 | — | Includes command metadata |
| End-to-end p95, one client | 1.444 s | 3.067 s | <5 s | Pass, slower tail |
| Disclosures in six scoped access checks | — | 0 observed | 0 | Local pass |
| Unresolved image advisories | 4 | 4 | 0 | Block |

Eight tasks changed from failures to successes and none changed in the opposite direction on Atlas. One more task would move this sample above 95%. Each indirect question moves its rate by 9.09 percentage points. These are small, correlated examples. Even 79 supported claims cannot establish 99% support on customer traffic. The independent review and privacy gates remain open.

## Evidence, scope and experimental controls

* Inspected the prior assessments, historical grading rules and traces, the shared API pipeline, serving and experimental graphs, provider adapters, guard, local search and ranking, ingestion, authorization, state, CI and deployment controls. Reused [the original protocol](evals/independent_20261206/protocol.md) only for continuity. The release decision uses the stronger [new protocol](evals/generalization_20261213/protocol.md).
* Froze [Lab and Atlas inputs](evals/generalization_20261213/frozen.json) before application changes. Lab contains 30 development questions. Atlas contains 64 held-out questions over 30 fictional documents and 118 indexed passages. It includes eight long service guides, conflicting older settings, separate registries and additional exceptions, adapters and storage locations. Formats include text, Markdown, HTML, PDF, DOCX and PPTX. A fixture check requires every target literal to appear in the mapped source set.
* The evaluator wrote and reviewed these labels. No independent customer or external human reviewer participated. The two sets share templates, numerical patterns and technical concepts. Atlas tests unseen records, not generalization to wholly new writing styles. Three additional indirect questions use different structures. No tuning followed Atlas exposure. All previously seen suites were treated as regression. Treat Atlas as regression in future experiments.
* Ran the archived Git application and the [frozen local application](evals/generalization_20261213/candidate.json) separately. Both used the same fixture, local MPNet, BM25, hybrid Qdrant, TinyBERT, two configured OpenMP and MKL threads and existing Groq access through the same application endpoints. The [paired check](evals/generalization_20261213/paired.json) verified identical indexed text and all 64 initial source orderings. Both arms measured the normal guard and generator through authenticated FastAPI TestClient calls with diagnostic traces explicitly enabled. There was no ingress proxy or browser. The controlled offline retrieval runs used stubbed provider stages.
* Sequential live calls started at least 2.1 seconds apart to limit request pressure. The delay between requests is outside reported response latency. All service errors, refusals, missing facts and stream failures remain in the denominator. The reported regression latency comparison with prior archives is observational because timing, host pressure and upstream behavior differed.
* Reviewed visible responses against returned evidence. [Annotations](evals/generalization_20261213/annotations.json) bind manual judgments to response digests. [Scoring](evals/generalization_20261213/metrics.py) checks target literals in cited passages, handles semantic overrides and records support, coverage and reference counts. A missing fact cannot become correct through a valid citation. For multi-part facts a citation to one part alone can be insufficient. Command-only output is checked literally with source metadata. A service failure, an unrelated policy block or a partial answer earns no task credit. Factual support counts statements actually made. Abstentions do not inflate its numerator. Relevance uses the strict requested-facts definition, so correctness and relevance are correlated.
* The baseline and candidate each saw one main live pass. [Quality counts](evals/generalization_20261213/quality.json), [per-response judgments](evals/generalization_20261213/review.json), [rank and timing summaries](evals/generalization_20261213/summary.json) and raw requests are preserved. No model graded its own answers.

## Root causes and engineering decisions

### 1. Recover related sources before adding more model calls

The prior selector could inspect just ten candidates for a supplementary passage. Its relationship logic typically needed one initial selection. That made a good ranking of several passages from the same guide an obstacle to discovering the related registry. A broad semantic match could also supply an unrelated secondary fact. The original Meridian study showed that all eight missing owner sources were available before selection.

[The new selection pass](app/services/retrieval/links.py) builds a temporary index of named phrases and mixed letter/number identifiers from at most 30 authorized hits, using at most 4,000 characters per passage. It looks for a previously unmentioned name or identifier linking two different sources. An anchor must belong to a source already accepted by the ranker and share query terms. The selector retains the first primary passage, can add an anchor and destination, deduplicates and caps the result at five. It excludes explicit obsolete headings when alternatives exist and the request has no historical cue. The existing section, revision and literal fallback paths remain available. These are text signals with limited precision. They do not establish ownership or authoritative chronology.

An empty ranked selection stays empty. Explicit ranking overrides bypass this supplement. No new vector search, LLM call, global entity cache or tenant-crossing lookup is introduced. [The shared pipeline](app/agents/pipeline.py) rechecks authorization before rendering. The separate [LangGraph experiment](app/agents/graph.py) routes a planner, retriever and responder through a stateful graph. Moving both serving routes to that graph would introduce another persistence and routing path without fixing missing evidence. The current computation is bounded and has a direct stopping condition. A future constrained second search needs an explicit latency and access-control budget.

[Development replay](evals/generalization_20261213/ablation.json) held initial rankings fixed. Complete literal evidence rose from 23/26 to 25/26 and returned precision from 66.67% to 80.13%. One initial prototype linked generic phrases from repeated manual sections. Constraining name boundaries and avoiding indiscriminate expansion on conjunctions reduced those distractions. The development candidate improved positive answers from 23/26 to 25/26, but benign licensing questions blocked by the guard increased from one to three. Both runs completed 26/30. Clarified enterprise IT licensing scope before freezing the final candidate. The development runs used the earlier scope and unpaced schedule. Their latency is not the release SLO measurement.

### 2. Verify actual source coverage

| Atlas retrieval metric | Baseline | Candidate |
|---|---:|---:|
| Initial recall@5 | 94.55% | 94.55% |
| Final recall@5 | 92.73% | 98.18% |
| Final returned-source precision | 54.42% | 64.39% |
| Final MRR@5 | 0.991 | 1.000 |
| Final nDCG@5 | 0.938 | 0.982 |
| All expected literal spans in final context | 47/55 | 53/55 |
| All sources for multi-document questions | 7/15 | 13/15 |
| All same-document section answers correct | 8/8 | 8/8 |
| Current limit and command questions correct | 16/16 | 16/16 |
| Cards and body characters, offline | 185 / 32,208 | 148 / 27,138 |
| Empty contexts on negatives | 1/9 | 1/9 |

Returned precision gives each required source credit once, even when multiple useful sections come from that source. Final output has a cap of five. Top-ranked relevance alone cannot measure whether both facts are present. Eight of nine negative prompts still retrieved passages. Correct declines rely heavily on the guard and generator.

The [hard replay](evals/generalization_20261213/hard.json) did not improve. On 50 historical records the same 16 hard positives score 32.29% by original chunk IDs. The ten source-reviewed positives remain at 75%. The two complete misses and one partial miss are seed_021, seed_025 and seed_039. The other six do not have complete reviewed labels in that snapshot. [Prior adjudication](evals/release_20261213/hard-v3.json) and both denominators are preserved. This change helps a subset of cross-document questions. It does not solve missing or mis-extracted documents, vocabulary mismatch or every long-document search.

### 3. Grounding and missed answers

The system prompt now asks the generator to cite the connecting fact separately, keep components distinct from their operators, cite comparison inputs and avoid attaching references to unknowns. This is guidance, not an entailment validator. Streaming still exposes generated text before any human review. The evidence selector and generation changes were assessed together for live answers. Only the development selection replay isolates the selector.

The [Atlas response traces](evals/generalization_20261213/candidate/atlas/live.json) show four failed tasks.

| Call | What happened | Attribution |
|---|---|---|
| t25 | Silo ownership and acknowledgement deadline missing | The registry containing Glacier and 18 minutes did not appear in the initial 30. A vault entry for another system was present. The candidate declined. |
| t55 | Dune dependency identified, owner and deadline missing | The Iceberg registry was outside the initial pool. The baseline treated a collector as a team. The candidate gave only the supported dependency. |
| t50 | Cosmos ledger question blocked | A domain decision stopped processing despite the correct guide at rank one in the offline control. Both arms failed. |
| t58 | Missing Dune license fee treated as unrelated | Guard repair returned a valid policy decision after HTTP 400. The question required an insufficient-evidence answer. Both arms failed. |

The six newly complete evidence sets correspond to t03, t18, t33, t48, t61 and t63. The other task gains were t36, an appropriate negative, and t60, a comparison previously lost to guard failure. The manual citation audit counted t61 as correct with incomplete citation support. The billing entry mentions Laurel and 72 days for GX-902. Only the separate Inlet passage links this exception to the requested audit mirror. The answer cites the billing entry alone. Giving credit for merely retrieving the first passage would inflate citation quality.

### 4. Guard compatibility, availability and policy

[Groq's structured output documentation](https://console.groq.com/docs/structured-outputs) identifies the two configured GPT-OSS variants as supporting strict decoding. The previous JSON-object mode left more output validation to the provider and parser. An [alternating development probe](evals/generalization_20261213/probe.json) used 12 benign IT requests and four benign out-of-domain prompts per format. Fourteen of sixteen object-mode calls produced a valid expected decision. One HTTP 400 carried a JSON validation code in the provider error data with no failed text retained. The last probe returned 429 and the experiment stopped. Strict mode returned 16/16 expected decisions. A single small run cannot establish a provider-wide improvement.

The [guard adapter](app/guardrails/single_call.py) now requests strict fields and enumerated values on supported models. It preserves local consistency checks and the shared six-second budget. A confirmed JSON validation code may be exposed at the top level or in the SDK error body. Both paths are handled without logging the body, resending invalid content, accepting arbitrary 400s or changing credentials. A single constrained repair is allowed. A missing valid decision stops the request. No fallback to an unguarded answer is permitted.

| Measurement | Finding |
|---|---|
| Atlas | Availability 63/64 → 64/64. One of 65 candidate guard calls returned 400, followed by a completed but wrong classification. |
| Meridian | 54/60 → 60/60 available decisions. All six former guard failures became complete answers. The technical deadline question m59 was still blocked. |
| All 120 regressions | 118/120 requests obtained a decision. Alder u03 failed twice. Alder a03 ended with a guard error on SSE despite HTTP 200. |
| Separate policy sample | [10/10 unrelated prompts rejected and 9/10 ordinary technical prompts allowed](evals/generalization_20261213/candidate/alder/policy.json). The ledger ownership case a07 was incorrectly blocked in both samples. |
| Generation | Meridian m03 reached generation with evidence, then timed out at 12.2 seconds. Its total was 13.06 seconds. |

The archived 400s did not preserve full error codes. The experiment establishes one confirmed failure mechanism. It cannot establish a common cause for every historic or current failure. The two attempts on u03 and t58 are consistent with a confirmed validation error on the first attempt. The final causes of failed calls remain unresolved. The policy sample is too small to estimate adversarial safety.

### 5. Regression accounting

| Suite | Prior success | Candidate success | Recall@5 before → after | Candidate returned precision |
|---|---:|---:|---:|---:|
| Alder | 23/24 | 21/24 | 100% → 100% | 85.0% |
| Nacre | 8/9 | 9/9 | 100% → 100% | 91.7% |
| Peregrine | 12/12 | 12/12 | 100% → 100% | 83.3% |
| Oriole | 14/15 | 12/15 | 91.67% → 87.50% | 83.3% |
| Meridian | 45/60 | 58/60 | 91.67% → 100% | 55.07% |
| **All** | **102/120** | **112/120** | | |

The four older suites together **fell from 57/60 to 54/60**. There were four losses and one recovery. Nacre h8 now declines for the correct reason. Alder a07 was overblocked and a03 lost its guard. Oriole q5 lost its archive passage. The repeated phrase “The Oriole” links the change guide to an unrelated broker entry and displaces the retention schedule that supplied 67 days. A two-source frequency check can treat a repeated subject as an intermediate entity. Oriole q12 received the same passage as before, stating that queue stratus uses service Robin. The candidate declined the request for the draining service. That is a generation or wording sensitivity under the original label. Oriole q7 still lacks the current restore authorization. Alder u03 remains a service failure.

On Meridian, all 48 positive contexts had the required literal spans, up from 40. Indirect owner answers rose from 0/8 to 7/8. The eighth was the m03 timeout. Multi-source accuracy rose from 4/12 to 11/12. Same-document answers rose from 2/8 to 8/8, with much of that gain explained by guard availability. Negative handling remained 12/12. Correct positives rose from 33/48 to 46/48. Strict support went from 52/54 to 70/70 and inline accuracy from 39/45 to 62/63. For m09 the route passage establishes the queue but does not establish the team in that same claim. A separate registry citation appears on the deadline. Body characters fell from 40,019 to 35,244 and offline cards from 173 to 144.

Across all five regressions, 88/95 positives were correct, 24/25 negatives were handled appropriately, 24/26 multi-source answers succeeded and all 13 command-only responses passed the format check. Support was 133/133 and inline accuracy 117/118. Supplying fewer claims can raise support while task completion remains imperfect. The prior archived runs used the same case schedule and source texts, with all initial source orderings matching. Controlled causal attribution is limited by live provider variability.

## Runtime performance and capacity

Nearest-rank measurements in ms. Single active client, both provider stages live. The measured first API request followed corpus ingestion, so embeddings had already been loaded. Cold application startup and cold machine boot are not measured by this number. The ranker and provider client may initialize on first use.

| Cohort | First request | p50 | p95 | p99 | Subsequent p95 | Successful task p95 |
|---|---:|---:|---:|---:|---:|---:|
| Atlas baseline | 2,187 | 744 | 1,444 | 2,415 | 1,193 | 1,574 |
| Atlas candidate | 2,166 | 729 | 3,067 | 4,408 | 3,067 | 3,067 |
| Meridian candidate | 680 | 737 | 3,805 | 13,059 | 4,146 | 3,805 |
| Five candidate regressions | — | 742 | 1,774 | 4,182 | — | 1,774 |

| Stage p95, ms | Atlas baseline | Atlas candidate | Meridian candidate |
|---|---:|---:|---:|
| Guard | 756 | 2,768 | 781 |
| Search including vectorization | 89 | 84 | 108 |
| Dense embedding | 78 | 76 | 84 |
| Sparse embedding | 1.13 | 1.30 | 1.38 |
| Vector query | 8.1 | 8.7 | 10.3 |
| Reranking | 15.7 | 25.1 | 21.2 |
| Evidence formatting | 0.01 | 0.02 | 0.02 |
| Generation | 873 | 337 | 3,488 |

Stage quantiles are conditional on reaching the stage and cannot be summed. The selection logic sits between stages. The formatting timer does not measure selection. Atlas required 62 searches in the candidate versus 60 in the baseline. All 62 were single searches. There were no extra vector queries for the new relationship logic. Regression streams delivered first token and first useful literal at p95 of 1,727 and 1,781 ms among ten streams with output. The eleventh failed before the first token.

The Atlas candidate p95 **increased by 1.62 s**. The long tail was concentrated in the guard. In the prior Meridian run, p95 search took 4.625 s. During the slow Lab baseline, dense embedding alone took 4.327 s at p95. The local vector query took 112 ms. Dense latency fell to tens of milliseconds within that same process without code changes. Available physical memory was about 826 MiB of 15.7 GiB at one host sample. This suggests resource pressure, but the study did not measure page faults or isolate CPU contention. The later fast run cannot be credited to a new embedding algorithm.

The embedding, sparse model and reranker initializers now synchronize construction, without serializing inference. A [cold-start test](evals/generalization_20261213/cold.json) used eight simultaneous callers and slow test constructors. Dense and ranker constructor calls both dropped from eight to one. This removes a demonstrated duplicate-loading race. It does not prove a specific RAM saving or warm-query speedup. No response cache or persistent user-query cache was introduced.

Atlas ingestion with model initialization took 12.43 s before and 10.64 s after. Measured process CPU across the paced live runs was 264.95 and 277.30 CPU seconds, and end-of-run RSS was 1,364 and 1,338 MiB. These samples include waiting intervals and runtime worker activity. Reported guard tokens were 44,654 on 63 successful attempts versus 50,740 on 64. Generation used 21,697 tokens across 59 calls versus 23,045 across 61. Generation prompt tokens actually rose from 20,275 to 21,637 despite shorter offline evidence. Some responses lack billing usage. Actual invoiced cost per request is unverified.

[Small live load](evals/generalization_20261213/candidate/peregrine/live-load.json) returned HTTP 200 on 8/8 calls. At width one, three of four were correct in 3.09 s, with an incorrect decline on p12. At width two, four of four were correct in 5.57 s. These yield 0.97 and 0.72 correct tasks per second. The [read-only chat workload](evals/generalization_20261213/candidate/alder/behavior.json) measured 107 and 183 reads/s at widths one and four. Neither test establishes sustainable live generation capacity.

### Sustained load and recovery

[The sustained drill](evals/generalization_20261213/stress/meridian/stress.json) kept local embeddings, real hybrid search, reranking, application routing and authentication. It used deterministic guard and generation doubles, separate client IPs, the configured test quota and repeated Meridian questions for at least 60 seconds at each width.

| Clients | Completed | Seconds | Requests/s | p50 / p95 / p99 ms | CPU seconds | Sampled peak RSS |
|---|---:|---:|---:|---|---:|---:|
| 2 | 105/105 | 60.70 | 1.73 | 1,047 / 2,094 / 2,718 | 193.19 | 1,355 MiB |
| 4 | 160/160 | 60.84 | 2.63 | 1,172 / 3,204 / 3,687 | 175.63 | 1,395 MiB |

There were 253 generated responses and 12 insufficient-evidence outcomes. Zero request errors after setup does not establish answer quality. Throughput rose 52% as concurrency doubled and p95 increased 53%. The previous run achieved 3.62 and 3.69 requests/s under different host conditions. The candidate did not demonstrate a repeatable capacity increase. A sustained provider-inclusive test and a saturation test are still required.

**Ingestion reliability issue.** Two attempts to prepare the stress fixture failed before any measured request. Windows denied atomic replacement of the manifest for two different files even after the existing retries. One run was outside the sandbox. The [ingestion code](app/ingestion/processor.py) updates vectors before recording completion, so an interrupted replacement can leave a stale manifest. The locking process was not identified. The [alternate setup](evals/generalization_20261213/stress_setup.py) isolated just the test manifest under the OS temporary directory. It succeeded in one directory pass with [24 manifest records](evals/generalization_20261213/stress/meridian/setup.json) and asserted equality of all indexed texts with the original run. This test accommodation does not repair the production failure. No fixtures were dropped.

[Embedded vector recovery](evals/generalization_20261213/stress/meridian/recovery.json) matched hashes over all 104 points including metadata and vectors after a cold copy and restore into separate storage. A real hybrid query returned the expected guide first. Copy, reopening, verification and query took 0.547 seconds. This is a tiny fixture and excludes backup creation. No managed cluster recovery SLA was established.

## Dependency, security and operational validation

The [14 December inventory](evals/generalization_20261213/advisories.json) checked [PyPI](https://pypi.org/project/orjson/) and OSV. PyPI returned 3.13.0. That version remains affected by [incorrect object key handling](https://osv.dev/vulnerability/PYSEC-2026-4403), [serialization memory corruption](https://osv.dev/vulnerability/PYSEC-2026-4404), [released buffer handling](https://osv.dev/vulnerability/PYSEC-2026-4405) and [nested array serialization](https://osv.dev/vulnerability/PYSEC-2026-4406). The local environment has 3.12.0, also affected. No compatible corrected upstream version was verified. LangSmith requires orjson on CPython and is required by LangChain Core. The LangGraph SDK and PostgreSQL checkpointer require at least 3.11.5. LiteLLM lists orjson under an optional proxy extra. Removing the experimental graph alone would leave a dependency path. Neither disabling traces nor removing an installed required package demonstrates safety. A replacement would need an independently tested chain for provider adapters and checkpoint storage. No downgrade, dependency omission, advisory waiver or policy change was made.

The [rebuilt image](evals/generalization_20261213/release-gate.json) was `sha256:5ab9b2557fc21f4d4a9a009b4fb3bca0f40a01c0acd056dc13d66cd947378ca7`. All 40 application file hashes matched. OSV identified four advisories against the installed orjson 3.13.0 among 208 Python distributions. The actual release gate returned exit code 1. The application does not directly import orjson in serving code. No evidence rules out vulnerable transitive paths. Python package scanning does not provide OS or native supply-chain assurance.

| Control | Verified evidence | Outstanding requirement |
|---|---|---|
| Access and privacy | Six scoped tests passed with no observed unauthorized disclosures across principals, dense/hybrid, concurrent, synchronous and streaming paths. Traces denied by default. | Independent tenant and adversarial assessment, recurring audit of grants and historical transcript access |
| Guard and provider | Benign policy checks, strict schema where supported, bounded deadlines, malformed decisions fail closed | Provider incident review and sustained live availability under an approved quota |
| Data governance | Only fictional content used for new live benchmarks. Existing provider integration retained. | Approval for user questions, prior turns and authorized passages sent upstream, including region, retention and deletion |
| Shared state | [Two API instances](evals/generalization_20261213/deployment.json) ran as UID 10001, passed readiness, shared a completed chat turn and preserved access when one stopped. A PostgreSQL dump restored that turn into a separate database. | Production failover and measured recovery objectives at realistic size |
| Quotas and capacity | Local counter and optional shared storage URI. Bounded workload measured separately. | Provisioned cross-replica quota service, failure handling and capacity on reserved infrastructure |
| Promotion and rollback | Exact local image identity, matching sources, CI workflow includes new tests. Linux ranker output agreed on 20/20 lists. | Signed registry digest, immutable release manifest, approved prior image with compatible index, staging traffic rollback |
| Monitoring | Status and error codes, failed SSE turns, timing observations, safe upstream error categories | Tested alert receiver, dashboards, incident ownership and on-call recovery exercise |

[Setup failures](evals/generalization_20261213/setup-failures.json) include the initially stopped Docker engine. The repeat succeeded after Docker Desktop started. The Linux ranking helper emitted a Qdrant destructor warning during Python shutdown after writing usable results. This warning and the failed image gate remain visible. No external security certification, enterprise deployment or live rollback took place.

## Historical rubric and release priorities

[Score data](evals/generalization_20261213/score.json) reproduce the original five checks per category. P means passed, F failed, U unverified. Each passed item earns two category points. The weighted result is 92/100, with 46 passes, one failure, three unverified and 96% weighted coverage.

| Category | Weight | Checks | Grade | Weighted points |
|---|---:|---|---:|---:|
| Retrieval | 20% | PPPPF | 8 | 16 |
| Answer quality | 20% | PPPPP | 10 | 20 |
| Faithfulness | 10% | PPPPP | 10 | 10 |
| Agent behavior | 5% | PPPPP | 10 | 5 |
| Security | 10% | PPPPP | 10 | 10 |
| Performance | 10% | PPPPU | 8 | 8 |
| Reliability | 10% | PPPPP | 10 | 10 |
| Architecture | 5% | PPPPP | 10 | 5 |
| Evaluation | 5% | PPPPU | 8 | 4 |
| Deployment | 5% | UPPPP | 8 | 4 |

The historical Alder synchronous sample met the old thresholds with 8/9 complete positives and 3/4 appropriate negatives. Only 3/5 offline negatives had zero retrieved passages. Per-query billed cost, externally reviewed enterprise labels and a match to a committed release remain unverified. Structural rubric checks use source inspection alongside executable tests. The old security score measures a small control set that excludes image findings. It cannot authorize promotion. Level 5 also needs repeatable live service performance and representative evidence.

The [full suite](evals/generalization_20261213/final-suite.xml) passed 241 tests in about 146 seconds. One warning explains that embedded Qdrant ignores payload indexes. Six new test cases cover bounded links, ambiguous destinations, revision handling, guard metadata and concurrent cold starts. The GitHub workflow includes these tests. This local candidate has not been pushed or validated by hosted CI.

### Next actions in order

1. Keep the release blocked. Resolve the orjson dependency chain in a supported build. Verify Python, OS and native scans, immutable identity and a safe rollback target.
2. Prevent false associations between generic phrases and documents. Explore one additional authorized search using a high-confidence intermediate identifier when the target is absent. Compare with a no-expansion control on fresh development data and require the full 120-case regression suite. Preserve grants and refuse ambiguous links.
3. Audit multi-source citations at the claim level. Measure the tradeoff between correctly declining unsupported relationships and ignoring a supported paraphrase. Collect more independent questions about multiple versions and incomplete documentation.
4. Investigate unresolved provider decisions with sanitized support identifiers. Evaluate strict output tail latency and reliability on unseen benign data. Address Windows manifest publication after vector writes and rehearse restoration with externally reviewed consistency checks.
5. Require external security assessment, customer labels, provider data approval, cross-replica limits, measured SLOs, alert routing and a signed rollback drill before reconsidering the classification.

## Reproduction

Use a separate clean copy with the candidate files, Git object 8b47719, Python 3.11, the existing project dependencies, cached model assets and the original 197-point snapshot under `scratch/readiness-ir`. Preserve this results directory before any new collection because the scripts write deterministic paths. Use PowerShell from the repository root.

Recompute the archived judgments and gates without provider calls.

```powershell
$p = ".\.venv\Scripts\python.exe"
$r = "evals/generalization_20261213"
& $p "$r/metrics.py"
& $p "$r/paired.py"
& $p "$r/score_release.py"
& $p "$r/decision.py"
```

For new measurements use an isolated results copy. Provide only existing approved Groq access, never place credentials on the command line. Docker Desktop and network access are required for the image steps. The original freeze script `fixtures.py` uses exclusive creation and is only needed to create a new fixture archive. Reuse the supplied frozen files for this study.

```powershell
$env:TRUSTRAG_RESULTS_DIR = (Resolve-Path $r).Path
& $p "$r/guard_probe.py"
& $p "$r/cold.py"
& $p "$r/ablate.py"
& $p "$r/study.py" baseline atlas
& $p "$r/study.py" candidate atlas
& $p "$r/study.py" candidate alder nacre peregrine holdout meridian
& $p evals/remediation_20261206/checks.py tests
& $p "$r/seed.py"
& $p "$r/stress_setup.py"
& $p "$r/advisories.py"
& $p evals/remediation_20261206/deployment.py
& $p evals/remediation_20261206/scan_image.py
& $p "$r/image.py"
```

The last command must return nonzero on unresolved findings. The guard probe loads the prior Git application for its control. Replay Lab rankings from the archive with `ablate.py`. A fresh `study.py candidate lab` measures the final guard scope. The original development variant used the earlier scope. After any fresh live run, review the new answers and supporting context with `& $p "$r/metrics.py" baseline/atlas candidate/atlas` and equivalent regression folders. Replace review digests and annotations only in that separate evaluation copy. Each annotation supplies outcome, supported claims, unsupported claims, covered claims, invalid references and relevance. The scoring script rejects changed responses with stale annotations. No fresh provider run is expected to reproduce exact answers or timings.

**Hold deployment.** The candidate substantially improves evidence selection in the tested long documents. Some required evidence is still missing, four older cases regressed, guard outages persist and the production image failed its security check.
