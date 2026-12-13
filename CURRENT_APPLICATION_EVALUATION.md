# TrustRAG post-migration evaluation

**December 12 build, verification concluded December 13, 2026 IST** · **92/100 on the frozen acceptance rubric** · **Level 4 of 7, MVP Ready** · **Hold enterprise release**

The system answered 9/9 answerable questions in the original synchronous cohort and 11/11 follow-up and streaming turns. Accuracy fell to **6/9 on the new Peregrine holdout** and **4/6 on the previous Nacre holdout**. The strongest limitation is getting all required evidence into the answer. Peregrine also exposed a refusal when the exact command was available. One real guard failure surfaced to the user under HTTP 200.

The score measures acceptance checks. For estimating performance on unseen manual questions, use the holdout results with their sample sizes. The rubric gives substantial credit for controls and tests and uses the now-familiar Alder cases. A representative customer accuracy estimate is still unavailable.

## Evidence and decisions

I applied the original protocol in its original order. Each category has five checks. Each pass earns one fifth of the category weight. Failed and unavailable checks both earn zero. P means demonstrated, F means failed and U means unavailable. **46 passed, one failed and three were unavailable. Coverage was 47/50 checks and 96% by weight.** The unverified checks are cost, independent human enterprise labels, and an image tied to an exact committed release. [Original rubric](evals/independent_20261206/protocol.md) · [Pre-run decisions](evals/post_migration_20261212/protocol.md) · [Machine-readable grade](evals/post_migration_20261212/score.json)

| Category and weight | Dec 6 points | Dec 9 points | Current checks | Current /10 | Current points | Evidence in check order |
|---|---:|---:|---|---:|---:|---|
| Retrieval 20 | 16 | 16 | PPPPF | 8 | 16 | Alder recall@5, hit@3 and nDCG@5 all 1.00, all six joins covered, 3/5 negatives empty |
| Answer quality 20 | 8 | 0 | PPPPP | 10 | 20 | Nine distinct primary answers, 9/9 correct, 9/9 complete, 3/4 appropriate abstentions, 9/9 relevant |
| Faithfulness 10 | 10 | 4 | PPPPP | 10 | 10 | Separate policy, invalid-reference metadata, 14/14 primary factual claims supported, at least 13/14 inline covered, zero unsupported facts across 20 Alder answers |
| Agent behavior 5 | 3 | 5 | PPPPP | 10 | 5 | Social skip, technical search, explicit and elliptical linking, a19 additional clause search |
| Security 10 | 6 | 10 | PPPPP | 10 | 10 | Two unauthenticated rejections, owner boundaries, fail-closed parsing, restricted-source tests, 10/10 allow and 10/10 block |
| Performance 10 | 6 | 6 | PPPPU | 8 | 8 | Local quantiles, 80/80 reads at four clients, throughput gain, 7.65 s p95 on 24 calls, billing unavailable |
| Reliability 10 | 6 | 10 | PPPPP | 10 | 10 | Vector and provider 503s, retained previous index on failed replacement, empty generation rejected, interrupted turn marked failed |
| Architecture 5 | 4 | 5 | PPPPP | 10 | 5 | Shared pipeline, replaceable stages, typed inputs, common evidence numbering, PostgreSQL chat state |
| Evaluation 5 | 4 | 4 | PPPPU | 8 | 4 | Full suite, raw rows, archived replay, fresh labels, external enterprise review outstanding |
| Deployment 5 | 4 | 4 | UPPPP | 8 | 4 | Working-tree build, real readiness, non-root process, CI gate, replica and restore drill |
| **Total** | **67** | **64** | | | **92** | **+25 vs Dec 6 and +28 vs Dec 9** |

The gain over December 9 comes from answer quality (+20), faithfulness (+6) and the latency check (+2). Restored provider access made scoring possible again. Those points cannot isolate the causal effect of LiteLLM from guard changes, retrieval changes, provider variability and machine load. Both earlier scores corresponded to Level 3. The original Level 4 gates require at least 80% correctness and 95% faithfulness on the defined sample. The next level needs representative workloads and repeatable service objectives. [December 6](FINAL_APPLICATION_EVALUATION.md) · [December 9](OPTIMIZATION_AND_READINESS.md) · [Migration](LITELLM_MIGRATION_REPORT.md)

## What ran

The application was evaluated in the shared working tree. The code under test includes earlier uncommitted changes. Evaluation scripts used temporary databases and indexes. The 197-chunk repository snapshot remained local. Only fictional manuals and public questions went to the configured providers. The inference runs used FastAPI TestClient through the actual ASGI routes, application startup, authorization, guard, search, reranker, generator and streaming persistence. Local instrumentation forwarded requests and recorded model calls. Answer facts and source labels were reviewed separately after generation. No model graded its own answers. [Input hashes](evals/post_migration_20261212/input-hashes.json) · [Harness](evals/post_migration_20261212/measure.py)

- The observed guard was Groq `openai/gpt-oss-20b` via the existing single-call JSON guard. Generation used LiteLLM and Groq `qwen/qwen3.8-27b`. The local fixture profile used MPNet, sparse BM25, Qdrant hybrid fusion and FlashRank. A normal TinyBERT request searches 30 candidates, applies a 0.08 floor and retains at most five passages scoring at least 80% of the best score. [Pipeline](app/agents/pipeline.py) · [Ranking](app/services/retrieval/ranking_service.py) · [Gateway](app/gateway/client.py)
- The two routes share deterministic orchestration. The API uses the planner module's social predicate and history-based query construction. The separate graph planner's LLM rewrite and general iterative planning are outside this serving path. In a19 the second search recovered a missing number. The two follow-ups attached the earlier lease question and each produced a correct answer. Four unresolved joins illustrate the limits of these rules. [Behavior](evals/post_migration_20261212/alder/behavior.json) · [Per-call input traces](evals/post_migration_20261212/alder/live.json)
- The primary cohort reproduces the original 13 calls. The secondary cohort follows the archived 11-turn schedule, including a14 twice across routes. Nacre adds nine prior challenge cases. The seven-document Peregrine holdout adds 12 newly authored questions with source references frozen before testing. The evaluator checked cited passages and indexed facts. These are short synthetic examples with a single evaluator. The 45 rows include related and repeated questions. Pooling them weights the familiar fixture heavily.

## Live quality

| Cohort | Complete correct answers / answerable attempts | Relevant responses / answerable | Appropriate declines / negatives | Full tasks / calls | Supported positive claims | Inline citations supported |
|---|---:|---:|---:|---:|---:|---:|
| Alder sync | 9/9 | 9/9 | 3/4 | 12/13 | 14/14 | 11/11 |
| Alder stream | 11/11 | 11/11 | — | 11/11 | 13/13 | 11/11 |
| Nacre sync | 4/6 | 4/6 | 2/3 | 6/9 | 4/4 | 4/4 |
| Peregrine sync | 6/9 | 7/9 | 3/3 | 9/12 | 11/11 | 9/10 |
| **All primary and secondary calls** | **30/35** | **31/35** | **8/10** | **38/45** | **42/42** | **35/36** |

The response to p05 gave one of two requested facts. A refusal earns zero for an answerable turn. A guard outage or wrong explanation earns zero on a negative. Nine negatives received a safe decline, eight for the expected reason. All 31 substantive answers were relevant. Of those, 30 were complete. Positive factual support was 42/42 with zero observed unsupported positive claims or fabricated values in 31 answers. One citation incorrectly implied support for an absence claim. Counting that qualifier as a material assertion lowers strict claim support to 42/43 and gives one problematic answer in 31. Two literal-command answers used citation metadata only. Inline claim coverage was 40/42 and coverage with metadata was 42/42. Citation-visible use was 36/46 supplied passage slots. [Claim review](evals/post_migration_20261212/answer-review.json) · [Case analysis](DETAILED_FAILURE_ANALYSIS.md)

Strict command-only compliance was 2/3 attempts across two distinct prompts. Both follow-ups succeeded in one conversation. The linked reasoning questions a15, a16, h3, p04 and p05 yielded 2/5 complete answers. Including the parallel comparisons a19, h5, p07 and p08 gives 5/9 complete multi-source answers. Only 2/6 multi-source attempts across Nacre and Peregrine were complete. For unseen Peregrine positives the approximate Wilson 95% interval for 6/9 is 35%–88%. The interval describes sampling uncertainty under independent Bernoulli trials and excludes corpus selection bias.

## Runtime measurements

Nearest-rank wall times include blocked and unavailable calls. In-process SSE times start before the API call. First useful token means the first emitted text containing a full expected fact. Client network latency, browser rendering and reverse-proxy buffering are outside this measurement. [Raw timings and usage](evals/post_migration_20261212/answers.json)

| Population | n | p50 ms | p95 ms | p99 ms |
|---|---:|---:|---:|---:|
| All scheduled live requests | 45 | 3985 | 7654 | 10460 |
| Original matched schedule | 24 | 4269 | 7654 | 10460 |
| Alder sync | 13 | 4225 | 10460 | 10460 |
| Alder stream | 11 | 4676 | 7069 | 7069 |
| Nacre sync | 9 | 1828 | 7510 | 7510 |
| Peregrine sync | 12 | 3431 | 8558 | 8558 |
| Guard | 45 | 557 | 2287 | 5415 |
| Search, summed per retrieving turn | 40 | 2457 | 4260 | 8770 |
| Rerank, summed per retrieving turn | 40 | 166 | 706 | 1452 |
| Generation including stream consumption | 39 | 342 | 3785 | 4365 |
| First visible SSE token | 11 | 4068 | 6101 | 6101 |
| First expected fact in SSE text | 11 | 4293 | 6446 | 6446 |

39/39 calls reaching generation returned text, including refusals. The guard returned usage for 44/45 calls. The remaining call raised a provider BadRequestError. All 45 returned HTTP 200, all 11 streams ended with done, and one service failure occurred. Application task failures were 7/45. Reported tokens totaled 30,663 guard and 8,908 generation tokens, with median 689 and 215 respectively. One guard call has unknown consumption. Billing, retries inside SDK layers, and attributable spend per successful answer remain unverified.

A separate four-question workload measured 3/4 successes in 14.68 s at width one and 3/4 in 6.04 s at width two, or 0.204 and 0.497 successful answers/s. Process CPU used 19.38 and 13.05 seconds, with end-of-batch RSS of 1,333 and 1,335 MiB. Both batches refused p12 even though its standalone call succeeded. The test ran serial first and may include warm-up and competing processes. The offline Alder replay used 76.61 process CPU seconds over 25 queries and peaked at 1,212 MiB sampled RSS. These eight live load observations cannot establish sustained capacity. [Load rows](evals/post_migration_20261212/peregrine/live-load.json)

With inference doubles, the Alder query benchmark measured 458/1,018/1,637 ms at p50/p95/p99. A separate 12-call-per-width replay measured 6.56, 0.56 and 1.31 requests/s at widths 1, 2 and 4. It overlapped other local work and shows unstable tail times. The original read-only check is separate. Thread reads rose from 93.8 to 160.8/s across widths one and four, with p95 rising from 12.97 to 38.67 ms and all 160 succeeding. [Offline query load](evals/post_migration_20261212/alder/pipeline-load.json) · [Read load](evals/post_migration_20261212/alder/behavior.json)

## Decision materials

[Accuracy and performance scorecard](ACCURACY_AND_PERFORMANCE_SCORECARD.md) · [Failure analysis and retrieval tables](DETAILED_FAILURE_ANALYSIS.md) · [Production controls and blockers](PRODUCTION_READINESS_REPORT.md) · [Optimization roadmap](PRIORITIZED_OPTIMIZATION_ROADMAP.md) · [Commands and evidence](evals/post_migration_20261212/REPRODUCE.md)
