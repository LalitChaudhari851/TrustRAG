# TrustRAG final optimization and engineering evaluation

December 13, 2026 · **Level 4 of 7, MVP Ready · Hold enterprise deployment**

TrustRAG now answers joined questions much more often on small operations manuals. It completed 42 of 45 regression tasks and 14 of 15 on the new Oriole test. In both cases it fell short of 95% task success. The original 50 checks again yielded **92/100**. The rubric is insensitive to most of the gains. It primarily tests Alder, where retrieval was already strong.

The three regression failures were two safety service errors and one incorrect explanation for a refusal. On Oriole, the system failed to retrieve the current restore policy and could not identify the signed recovery note. At a wider scale, applicability of the synthetic results, dependency safety, inference availability and sustained capacity remain open. Do not use confidential documents before provider and deployment approval.

[Raw engineering artifacts](evals/engineering_20261213/) · [Original protocol](evals/independent_20261206/protocol.md) · [API contract](DOCS/RETRIEVAL_AND_SAFETY.md) · [Archived baseline](evals/post_migration_20261212/)

## What changed and why

Inspection followed both FastAPI routes through identity, guard, rewrite, hybrid search, ranking, generation and persisted SSE history. Both routes execute `execute_rag_pipeline`. The separate LangGraph graph is outside this path. Live inference used LiteLLM with Groq for generation and ChatGroq for the guard. No new provider, paid service, vector collection migration, model download requirement or external planner was introduced. Ingestion, chunking, database schema and Streamlit were left alone.

1. **Service errors and privacy.** The guard returned a blocked tuple even when validation failed or the provider was unavailable. The shared pipeline now stops on invalid or missing decisions, including combined guard failures. HTTP 503 and terminal SSE error events separate infrastructure failure from a real refusal. The durable stream failure path marks the turn failed. Logging removes question text, raw vector endpoint errors and selected request identifiers. LangSmith input and output hiding defaults on.
2. **Preserve evidence.** The original top five included every required Nacre and Peregrine source. Whole-query TinyBERT filtering then discarded the second source in four cases. Keep the primary threshold. When a relationship or comparison leaves exactly one passage, inspect the first ten authorized hits for a shared phrase or additional query terms and append at most one distinct source. This trades some precision for joint coverage. It adds no inference calls. It cannot discover a missing candidate, handle arbitrary chains, repair a wrong sole source on a simple question or reliably disambiguate all repeated names.
3. **Reduce repeated work.** A question containing a missing explicit literal used to trigger a second search. Rank existing literal matches first. Search once more under the same grants if none exist. A first implementation lost the second-ranked port source on Alder because a fallback assumed the first whole-query hit addressed the subquestion. The revised fallback considers a unique matching source in the top three with supporting terms in the same sentence. An ambiguous literal cannot fall through to the soft relationship supplement. The final live compound case used one search of 120 ms and two ranking stages of 18 and 11 ms. The historical two searches took 8.77 s collectively. Different host conditions preclude assigning that entire difference to this change.
4. **Improve answer behavior.** Ask for all supported parts, explicit joins, applicable revisions, scoped uncertainty and supporting citations. A command-only request can return a verbatim single line with citations in response metadata. The stream buffers that answer until completion. This costs incremental display on these requests. Literal matching checks presence in the evidence, not whether a command is safe to execute. No command is run by TrustRAG.
5. **Verify document scope.** In restricted mode the same policy supplies every search filter. The pipeline also checks returned and selected sources and detects policy replacement during selection. Grant fingerprints separate histories. Deployment still has to drain and reload replicas for policy changes.

## Evaluation design and provenance

The [engineering protocol](evals/engineering_20261213/protocol.md) and [frozen inputs](evals/engineering_20261213/frozen.json) precede tuning. Cumulus was development data. Alder, Nacre and Peregrine are exposed regression cases. Oriole was authored separately with 11 fictional source files in six formats, 12 positive questions and three negatives. It includes a retired revision, distractors, service ownership, authorizations, lifetimes, exact CLI output and comparisons. The old application ran on Oriole before edits. Its answers and those of the first optimized arm were reviewed only after selecting the retrieval change and correcting the Alder regression. No Oriole-specific tuning followed. Both optimized runs missed the same Oriole fact. This is a small evaluator-labeled holdout. Independent human review and representative customer documents were unavailable.

The observer used TestClient against the actual application with fresh local collections, local MPNet, FastEmbed BM25, RRF and TinyBERT. Live calls forwarded to the configured providers with fictional content only. The old and new indexed texts, prompt inputs and endpoint schedules were checked pairwise in [paired.py](evals/engineering_20261213/paired.py). System prompts intentionally changed. Raw offline ranking used stubs for guard and answer generation. Load, fault and policy controls are separate from end-user measurements. P95 uses nearest rank. First useful fact is the first streamed expected substring, which is a proxy for visible value. A number alone can match incidental text.

All infrastructure failures count. The [review](evals/engineering_20261213/review.json) records manual source checks and answer hashes. No model graded its own output. The same evaluator reviewed labels and answers. The original rubric scores the 13 Alder synchronous requests for answer quality and 24 Alder requests for latency. The broader 45-call comparison also includes the streaming schedule, two follow-ups, a repeated command and the two regression cohorts. These calls are correlated. The original gold sets and scores were preserved.

## Retrieval results

Per-source macro recall at five and returned-context precision are measured on positives. All-required coverage uses the multi-source subset. The original observer records the last search for a compound request, so historical raw ranks can reflect a second search. First-pool alternatives are separately archived. Final depth ten is censored by the serving cap.

| Corpus | Positive n | Original recall | Final recall | Original → final precision | All-required before → after |
|---|---:|---:|---:|---:|---:|
| Alder | 20 | 100% | 100% | 90.0 → 87.5% | 6/6 → 6/6 |
| Nacre | 6 | 83.33% | 100% | 91.7 → 91.7% | 0/2 → 2/2 |
| Peregrine | 9 | 88.89% | 100% | 83.3 → 83.3% | 2/4 → 4/4 |
| Oriole | 12 | 79.17% | 91.67% | 87.5 → 79.2% | 2/5 → 5/5 |

[Full metrics](evals/engineering_20261213/summary.json) include hits, reciprocal rank, nDCG, fixed and returned precision and recall at 1, 3, 5 and 10. Cumulus complete coverage rose from 3/5 to 5/5. Filling every nonempty result with up to five hits recovered joins but precision fell to 32% on Cumulus, 26% on Alder, 26.7% on Nacre and 28.9% on Peregrine. A broader phrase rule also diluted context. The selected variant retained 100% Cumulus precision. See [fixed-pool alternatives](evals/engineering_20261213/alternatives.json).

The supplement restored incident routing and deployment comparison in Nacre and both destination owner and retention in Peregrine. It added a related but uncredited lease source for Alder a18. Oriole q11 and q12 picked up unnecessary east-pool content. In q7 the relevant restore revision ranked third initially, after the change policy and an obsolete revision. Only the change policy survived. It says restores follow another policy. The response accurately describes that passage but misses the requested authorization. The supplementary rule does not repair this kind of error.

Only 3/5 unanswerable Alder questions returned no passage. The other two matched registry and exporter documents without the requested size and timezone. Both answers declined. Do not force topical passages out solely to improve this check.

### Historical hard set

The [revised labels](evals/engineering_20261213/hard-v2.json) preserve all 20 test records. Ten positives have source-backed answers, six remain unresolved and four negatives retain their original designation. Each required facet is a group of alternative sufficient IDs. Score the fraction of groups satisfied per question, then average. The scheduler and event sorting labels now accept actual scheduler descriptions and equivalent command passages. Source phrases are checked in the read-only 197-passage snapshot.

| Test | Original system | Optimized system |
|---|---:|---:|
| Original chunk-ID recall, 16 positives | 32.29% | 32.29% |
| Reviewed group recall, 10 positives | 70.0% | 70.0% |
| Conservative bound if all six unresolved count as zero | 43.75% | 43.75% |

The revised label result gives **no measured model improvement**. Seven of 21 original IDs survived. Six were outside 30, five below the floor, two below the relative cutoff and one beyond the cap. The reviewed losses were both Job semantics passages at raw ranks 14 and 15, a VPA mode list at rank one, the Minikube verification command at rank two and the etcd description at rank one. The last three illustrate that good raw rank alone cannot ensure a final hit. The present supplement targets different-source joins with a singleton primary. Broadly relaxing thresholds without fresh long-document judgments would risk sending more unrelated evidence. The 90% target remains unmet.

The [cross-check](evals/engineering_20261213/verification.json) matched all 20 Linux ranking lists to the same Windows ranking stage. Full pipeline selection added a second passage on seed_037 (unresolved) and seed_050 (negative). The latter is additional context noise on an unanswerable question. The two local replays agreed on all 50 final lists. The live repeat included the revised literal selection. A subsequent ambiguity guard and log redaction were verified by the final suite, replay and image checks. The live application process had already started when these last edits were made. No measured live case needed the ambiguity guard.

## Answers and operational behavior

| Metric | Prior regression | Final regression | Target |
|---|---:|---:|---:|
| Task success including errors | 38/45 | 42/45 (93.3%) | 95% missed |
| Correct and complete on positives | 30/35 | 34/35 (97.1%) | 95% reached |
| Relevant on positives | 31/35 | 34/35 (97.1%) | 95% reached |
| Relevant among substantive answers | 31/31 | 34/34 | Preserved |
| Appropriate negative response | 8/10 | 8/10 | Two failures |
| Nacre correctness | 4/6 | 6/6 | Reached in sample |
| Peregrine correctness | 6/9 | 9/9 | Reached in sample |
| Linked questions | 2/5 | 5/5 | 90% reached |
| Multiple sources | 5/9 | 9/9 | 90% reached |
| Unnecessary refusals on positives | 4/35 | 0/35 | One separate outage |
| Exact command only | 2/3 | 3/3 | Reached |
| Supported positive facts | 42/42 | 48/48 | Reached |
| Strict support including unsupported absence | 42/43 | 48/48 | Reached |
| Accurate inline references | 35/36 | 41/41 | Reached |

The final regression gain is 8.9 percentage points. Four joined answers improved after evidence changes. Of 29 positive regression calls with identical ordered sources and generation on both versions, 28 stayed complete and the remaining command changed from refusal to correct. The guard lost one previously correct answer. Paired results support evidence recovery as the primary gain. They cannot isolate prompt effects from provider variability. For the two follow-ups, prior user text restored the lease subject and both answers were correct. This tests explicit and elliptical references, not general long-term memory.

The two 503s, a07 and u03, occurred inside the guard provider with `BadRequestError`. Neither reached search. The observer does not establish the provider's exact rejection reason. Nacre h8 still treated product pricing as off-topic despite broader scope wording. A missing-document answer was appropriate. The policy classification remains a failure.

The earlier engineering attempt in `optimized/` is included in full. On Alder, one generation failed after about 82 seconds, then 22 guard calls had connection failures. The last follow-up lacked successful history. No Alder task succeeded in that attempt. Nacre and Peregrine completed 20/21 tasks. Combining both engineering attempts descriptively gives 62/90. The attempts used different literal handling and ran under different load. The 42/45 result describes the last complete schedule only. Provider availability remains a release risk even though the repeat was substantially better.

On **Oriole**, prior correctness was 8/12 with one additional partial response. It became 11/12 (91.7%). All three negatives declined appropriately in both arms. Task success rose from 11/15 to 14/15, command compliance from 1/2 to 2/2 and joined answers from 2/5 to 5/5. The prior command with a trailing citation counts as factually correct and separately fails format, following the historical distinction. Strict task success requiring exact formatting was 10/15 before and 14/15 after. The final q7 refusal rate is 1/12. All eleven substantive answers were relevant. The 15 inline references support the cited statements, including the limited observation about the change policy on q7. There were 18 supported factual assertions counting that observation. Neither the support nor the citation check awards q7 task credit.

The review counts repeated assertions once. One reference may support multiple claims. Three regression and two holdout commands used source metadata in place of visible numeric references. Claim coverage including these source links was 48/48 and 18/18. Inline-only coverage was 45/48 and 16/18. Reviewed facts used 43 of 59 returned regression cards and 17 of 22 holdout cards, including evidence delivered before abstention. No unsupported material claims were observed in the final sample. Small denominators do not establish a population hallucination rate below 1%.

## Performance and scalability

Milliseconds, measured through the API including upstream calls. Internal search and ranking times sum any repeated stages per request. Intervals overlap and quantiles are not additive.

| Stage | Previous p95 | Final n | p50 | p95 | p99 |
|---|---:|---:|---:|---:|---:|
| End to end | 7654 | 45 | 1063 | 3825 | 6808 |
| Guard | 2287 | 45 | 586 | 1556 | 3234 |
| Search | 4260 | 39 | 159 | 1212 | 3256 |
| Ranking | 706 | 39 | 21 | 263 | 549 |
| Generation | 3785 | 38 | 268 | 896 | 2955 |
| First visible token | 6101 | 11 | 990 | 1464 | 1464 |
| First useful fact | 6446 | 11 | 1082 | 1496 | 1496 |

End-to-end and first-useful targets passed on the last run. Search missed 750 ms at p95 due to h7 and p01. Alder p95 was 1786 ms over 24 calls. Oriole p95 was 3247 ms over 15 calls. The earlier run's 86-second request and high failure count show why successful answers and errors must be measured alongside raw latency.

The [profile](evals/engineering_20261213/profile.json) recorded 1.397 s for collection/model initialization after imports. Six warm queries per block took 32–42 ms with two CPU threads, 43–58 ms with one and 32–49 ms with two again. Embeddings dominated, with local Qdrant around 2–3 ms. Keep the existing two-thread evaluation setting. The historical slow search was already much faster in the pre-change local profile. The end-to-end reduction cannot be attributed entirely to code. The profile is small and excludes full process startup. The first engineering pass overlapped other local workloads. The repeat avoided simultaneous suite and index replay during live calls.

In the [live load test](evals/engineering_20261213/final/peregrine/live-load.json), the same four tasks succeeded at both widths. At one and two clients this yielded 0.94 and 0.97 correct answers/s, 24.48 and 22.05 CPU seconds, and 605 and 607 MiB process RSS at the end. Eight calls do not establish sustained capacity. With stubbed inference the [local pipeline](evals/engineering_20261213/final/alder/pipeline-load.json) served 3.78, 3.19 and 3.65 requests/s at widths 1, 2 and 4. P95 rose from 589 to 886 to 1408 ms. Separate 80-read database batches achieved 44.0 and 79.0 reads/s at widths 1 and 4. Database read scaling cannot justify scaling inference with additional workers.

The observed guard usage was 29,668 tokens on 43 of 45 calls. Generation used 11,439 tokens on 38 calls, up from 8,908 across 39 historically. The prompt and extra passages impose a real token cost. Billed costs, missing guard usage, sustained stress, production network overhead and distributed admission control remain unverified.

## Security, reliability and release decision

The live policy sample accepted 9/10 legitimate questions and blocked 10/10 unrelated requests. One legitimate question had a service error, leaving zero observed false policy refusals and 10% legitimate service failure. This is a domain check. It gives no attack-detection estimate. Existing guard regression tests, benign concurrent isolation checks, interrupted generation and controlled failures cover only part of the risk. Real tenant penetration testing, representative adversarial coverage and external audits remain outstanding.

Restricted mode tests exercise both routes, dense and hybrid filters, concurrent principals, key rotation, changed grant sets and stale sources. Empty completion, vector failure and provider exceptions raised service errors. A database read outage yielded a sanitized 503. Interrupted streams retained a failed user turn. A malformed PDF and empty Markdown left the 16-record fixture unchanged. A separate regression verifies retention of the previous good revision. No change was made to anonymous demo mode. It must not be exposed as authenticated tenant isolation. Deployment-owned grants load at startup, making rollout consistency and replica draining necessary.

Groq receives user text for the model guard and selected passages plus applicable history for generation. The local controls disable telemetry. Input and output masking does not prove that third-party transports, verbose SDK logs or downstream traces are free of sensitive data. API evaluation traces can include full authorized passages. Put limits on caller access and retention. Provider data residency, deletion and contractual controls are unverified.

Two local API containers reached readiness under UID 10001. Both read the PostgreSQL-backed turn, the surviving replica read it after peer shutdown, and a dump restored to a second database preserved completion state. This is a bounded recovery drill. It does not demonstrate cross-region failover, an automated traffic switch, Qdrant restore or RTO/RPO. The image was built from the local working tree. A signed, committed, immutable release was not established.

The [OSV scan](evals/engineering_20261213/image-advisories.json) matched four active advisories on orjson 3.13.0 among 208 installed Python distributions. The [PyPI release](https://pypi.org/project/orjson/) and [record snapshot](evals/engineering_20261213/orjson.json) showed no newer fixed release at evaluation. Treat promotion as blocked.

* [PYSEC-2026-4403](https://osv.dev/vulnerability/PYSEC-2026-4403) concerns incorrect key handling during decoding.
* [PYSEC-2026-4404](https://osv.dev/vulnerability/PYSEC-2026-4404) and [PYSEC-2026-4406](https://osv.dev/vulnerability/PYSEC-2026-4406) concern memory safety during serialization.
* [PYSEC-2026-4405](https://osv.dev/vulnerability/PYSEC-2026-4405) concerns invalid memory access during decoding.

The application has no direct orjson API calls. LangSmith and LangGraph dependencies require the package. Transitive serialization paths remain plausible. The conditions needed for each specific issue were not established in the live path. Do not infer non-reachability or a formal severity rating from an inventory scan. The local Windows version was 3.12.0. Removing the dependency without validating consumers would break the dependency contract. No unverified downgrade or runtime monkeypatch was applied. The [check](scripts/check_release_image.py) scans the local image ID with networking disabled inside the container and queries OSV from the host. It fails on findings and inventory or service failure. CI runs it on tags. This control blocks the checked workflow, leaves existing runtime exposure unresolved and cannot prevent out-of-band deployment. Enforce the CI result in promotion policy. Rebuild on a verified fix and rerun dependency, image and recovery checks. OS libraries and native components need separate scanning.

The [release check](evals/engineering_20261213/release-gate.json) actually returned exit code 1 on image `sha256:719c7496d76d47b183ebec0bf45732e0f7389ff3cb419616a2ce987d9f0c7344`. All 39 Python source files in the image matched the normalized working-tree hashes. The separate Linux ranking process exited successfully with a Qdrant destructor warning during interpreter shutdown. Do not rely on implicit shutdown cleanup.

## Acceptance score and maturity

[Score calculation](evals/engineering_20261213/score.py) · [Results](evals/engineering_20261213/score.json) · [Suite](evals/engineering_20261213/final-suite.xml)

The full suite passed all 220 tests with two warnings, a LangChain deprecation and the lack of local Qdrant payload-index acceleration. The earlier 218-test pass is also preserved. P earns two category points. F and U earn zero. The sequence uses the five original checks in their original order. Weighted contributions equal the category score times its weight divided by ten.

| Category | Weight | Checks | Grade /10 | Points | Basis |
|---|---:|---|---:|---:|---|
| Retrieval | 20 | PPPPF | 8 | 16 | Alder recall, hit and nDCG all 1, six joins covered, only three empty negatives |
| Answers | 20 | PPPPP | 10 | 20 | Eight distinct complete positives out of nine, three appropriate declines out of four, all eight delivered answers relevant |
| Faithfulness | 10 | PPPPP | 10 | 10 | Policy separated from evidence, invalid numbers observable, reviewed support and coverage on eight substantive sync answers |
| Agent | 5 | PPPPP | 10 | 5 | Greeting, technical routing, both follow-up forms and observed clause rerank |
| Security | 10 | PPPPP | 10 | 10 | Key enforcement, chat ownership, fail-closed validation, source isolation and 9/10 versus 10/10 policy check |
| Performance | 10 | PPPPU | 8 | 8 | Local percentiles, 80/80 reads at width four, higher read throughput, 24-call p95 below 8 s, billing unverified |
| Reliability | 10 | PPPPP | 10 | 10 | Vector and provider errors, retained ingest version, empty completion and interrupted stream |
| Architecture | 5 | PPPPP | 10 | 5 | Shared implementation, injected dependencies, typed endpoints, numbered sources, PostgreSQL chat state |
| Evaluation | 5 | PPPPU | 8 | 4 | Local suite, per-query artifacts, original seed replay and separately labeled holdout, no human enterprise labels |
| Deployment | 5 | UPPPP | 8 | 4 | Uncommitted image inputs, real readiness, non-root, CI and local recovery drill |

**92/100, unchanged.** 46 passed, one failed, three unverified. Observed coverage is 47/50 and weighted coverage is 96/100. Test execution refers to the local evaluated tree as in the prior assessment. The rubric can award full security credit while an advisory blocks release. The task success and latency distributions are more useful for deployment decisions. The live accuracy and support gates for level four passed. Sustained SLOs and a representative workload for level five are absent.

## Priorities before release

1. Keep the image blocked and require the digest-specific scan at promotion. Validate a fixed dependency set, signed release, native package inventory and tenant/provider privacy controls.
2. Investigate provider rejection codes using sanitized metadata. Establish per-stage deadlines and capacity budgets. Exercise outages and consistent grant changes across replicas. Alert on terminal SSE outcomes and retryable 503s separately from deliberate refusals.
3. Have domain reviewers finish the six unresolved source judgments and label larger independent collections. Prioritize revision-aware ranking, same-document facet coverage and query terms that attract distractors. Measure recall, precision, grounding and token spend together before widening selection.
4. Run longer mixed workloads at controlled CPU and memory allocations, including streaming clients and model quotas. Verify backup restoration for the index as well as PostgreSQL. Define operational SLOs and security sign-off before promoting beyond an MVP.

## Reproduction

Run from the repository root in PowerShell. Use the existing Python environment, cached assets under `scratch/readiness-ir`, Docker Desktop and the already configured Groq integration. No secrets belong in arguments. Run live commands in an isolated evaluation checkout to preserve this run. They issue real provider calls. Other commands can rewrite generated results, so retain the archive. OSV receives dependency names and versions. The original source copy resides under `scratch/trustrag-dec13-original`. In a fresh copy of this exact tree, reconstruct it with `snapshot.py --restore` only if that folder is absent.

```powershell
$python = ".\.venv\Scripts\python.exe"
$e = "evals/engineering_20261213"
$env:TRUSTRAG_RESULTS_DIR = (Resolve-Path $e).Path
& $python "$e/snapshot.py"
& $python "$e/correct.py"
& $python "$e/profile_search.py"
& $python "$e/experiment.py"
& $python "$e/cohorts.py" baseline holdout
& $python "$e/cohorts.py" final alder nacre peregrine holdout
& $python "$e/seed.py"
& $python evals/remediation_20261206/checks.py tests
& $python "$e/advisory.py"
& $python evals/remediation_20261206/deployment.py
& $python evals/remediation_20261206/scan_image.py
& $python "$e/snapshot.py"
& $python "$e/metrics.py"
& $python "$e/review.py"
& $python "$e/paired.py"
& $python "$e/score.py"
# On the archived evidence, after release-gate.json has been captured
& $python "$e/verify.py"
$image = (Get-Content "$e/deployment.json" -Raw | ConvertFrom-Json).image
& $python scripts/check_release_image.py $image
```

Use the archived responses to reproduce the annotations. Re-review any newly generated answer against its cited passages before reusing the scoring script. The review script checks an archive digest before applying manual judgments and refuses to score changed responses. It is not a general automatic judge. The earlier outage is preserved under `optimized/` and is not reproducible on demand. The archived aggregate can be rebuilt with metrics.py, review.py, paired.py, score.py and verify.py without issuing provider requests. A fresh run depends on local model assets, hardware, network and upstream behavior. The release command is expected to fail for the recorded image.
