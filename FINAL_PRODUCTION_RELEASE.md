# TrustRAG production release assessment

13 December 2026 · Candidate based on commit `2ff424c` · **Do not release**

**92/100 under the original rubric, Level 4 of 7 (MVP Ready).** Regression success increased from 56/60 to 57/60. On the fresh synthetic holdout, success fell from 48/60 to 45/60. Three previously successful requests failed at the guard. Neither version solved any of the eight indirect ownership questions. The image also failed the dependency gate.

| New holdout or release control | Target | Observed | Decision |
|---|---:|---:|---|
| Task success | ≥95% | 75% | Fail |
| Correctness and relevance across requested positives | ≥95% each | 68.75% each | Fail |
| Source recall@5 | ≥95% | 91.67% | Fail |
| Multi-source accuracy | ≥90% | 33.33% | Fail |
| Strict factual support | ≥99% | 96.30% | Fail |
| Inline citation accuracy | ≥99% | 86.67% | Fail |
| Appropriate negative handling | ≥95% | 12/12 | Pass on sample |
| Single-client end-to-end p95 | <5 s | 6.175 s | Fail |
| Unauthorized disclosures | 0 | 0 observed in scoped tests | Pass locally |
| Unresolved image advisories | 0 | 4 | Fail |

The candidate remains suitable for controlled evaluation with fictional or cleared data. The existing security gate must remain in force. The most consequential quality gap is finding complete evidence across long files and separate routing directories. A familiar question can have several highly ranked passages about the right system while the answer to the second part sits elsewhere.

[Artifacts](evals/release_20261213/) · [Prior engineering results](FINAL_OPTIMIZATION_REPORT.md) · [Preregistered release protocol](evals/release_20261213/protocol.md) · [Operational contract](DOCS/RETRIEVAL_AND_SAFETY.md)

## Scope and design

The [last pushed revision](https://github.com/LalitChaudhari851/TrustRAG/commit/2ff424cdc1e725239878ebc32898595205692c90) passed its [GitHub validation job](https://github.com/LalitChaudhari851/TrustRAG/actions/runs/49081612702). The subsequent production work is evaluated as a local candidate. The [input inventory](evals/release_20261213/candidate-inputs.json) captures normalized hashes, dependency constraints and the starting revision. Neither the previous CI result nor a local digest is a signed deployment approval.

Rechecked serving, provider, guard, metadata, rate limiting, ingestion, Qdrant, ranking, storage, Docker and Actions against the prior report and raw results. TrustRAG's two serving endpoints use the same synchronous pipeline with a durable streaming wrapper. LangGraph is present but its graph does not select the API evidence. The application continues to use Groq via LiteLLM for generation and ChatGroq for the safety decision. No paid integration was introduced. The tests exercise ASGI endpoints, not a browser, ingress proxy or a multi-region deployment.

The [frozen inputs](evals/release_20261213/frozen.json) predate edits. A separate ten-example development study simulates candidate selection errors. The old Alder, Nacre, Peregrine and Oriole questions are regression only. Their original results come from the previous assessment. The new Meridian holdout uses 60 questions on eight fictional operational systems, including 48 positives, 12 negatives, 12 multi-source requests and eight same-document joins. Its 24 documents include long guides, older policies and a separate owner directory in six formats. Documents cover such operations as tenant exports, migration and certificate rotation. These are templated examples with correlated observations. No independent customer reviewers, real customer documents or external claim labels were available. Do not extrapolate population accuracy or calculate independent-trial confidence from repeated templates.

Meridian used a fresh export of the Git baseline and the candidate, with the same labels, ingestion routines, local MPNet/BM25, TinyBERT, endpoint schedule and provider account. Candidate behavior was fixed before reviewing baseline holdout answers. None of the old questions or Meridian outputs were used to tune decisions. Full evaluation traces required explicit opt-in in the isolated runner. Each arm used isolated collections. No customer corpus was sent to a provider. Instrumentation forwards live calls and records timing, stage status, indexed text, final cards and returned answers. The offline retrieval control stubs both model stages. The release study used a higher test quota to avoid treating a deliberate local rate limit as a ranking error.

## Decisions and controlled evidence

* **Guard availability.** Earlier 400s were not accompanied by a usable safety decision. A provider-confirmed JSON validation error or invalid model output permits one constrained repair. The repair uses the original question and a stricter system instruction. It does not echo the invalid model response, switch credentials, relax the decision parser or retry arbitrary client errors. Safety errors remain fail-closed. A single stage budget now bounds attempts and waits. A generic upstream bad request still requires investigation. The observed error class alone does not prove why Groq rejected it.
* **Generation.** The previous 30-second timeout applied separately to attempts and an earlier failed request lasted about 82 seconds. Generation now passes the remaining 12-second default budget to the SDK. The guard defaults to six seconds. Transient server failures are eligible for bounded retry before emission. Truncated or content-filtered completions cannot end as normally completed answers. SDK timeouts do not guarantee a wall-clock kill of a running thread or an active stream.
* **Evidence.** The previous rule discarded all additional passages from the same document. The candidate permits an additional section on explicit compound questions, checks for affirmative revision signals in current-policy requests, and filters generic terms that used to invite secondary passages. It checks at most ten already-authorized candidates, respects explicit ranking overrides, refuses empty primary evidence, and retains the five-passage cap. It can rescue low-ranked context but cannot discover evidence outside its search pool. The [development study](evals/release_20261213/development.json) improved from 4/10 to 10/10 expected selections. It is a mechanism test with supplied primary passages, not live end-user accuracy.
* **Negative handling.** Missing evidence is described in terms of available evidence. A result can be generated, insufficient, a policy refusal, a conversation or an explicit failure. A generated response may still be wrong. Count streamed errors and disconnects separately from HTTP success, and review answers independently. An explicit close propagates to the generator so the pending turn is marked failed. Clean cancellation inside Python does not establish reliable network-level disconnect detection.
* **Privacy and capacity.** Server-side opt-in now controls detailed traces. Raw request headers alone cannot activate them. Query responses are marked no-store. Normal citations and source material remain visible to the authorized principal. Optional SlowAPI shared storage configuration makes deployment-specific rate counters possible. No live distributed store was provisioned. The default deployment still has per-process limits, and the chosen store's driver is required.

## Ground truth and hard cases

The [third version of the hard labels](evals/release_20261213/hard-v3.json) includes the snapshot hash, per-question evidence and the review of all 197 indexed passages. It preserves the original and v2 labels and denominators. The four incomplete questions about all concurrency policies, missed-start semantics, an Apache Bench invocation and a Perl Pi job lack sufficient evidence in this snapshot. Two compound questions have partial evidence only. The data contains a Forbid example, one numerical starting deadline and a different load-generator command. None establishes the missing facts. These six are separately classified, with no credit added to the reviewed ten or removal from the original sixteen. This conclusion is specific to the indexed snapshot. Gaps can reflect missing sources or extraction.

The [hard replay](evals/release_20261213/hard.json) gave **32.29% → 32.29%** by original IDs and **70% → 75%** by reviewed groups. The entire gain was the second facet of seed_040, which pairs the API server role with etcd persistence. The Job semantics, VPA list and Minikube verification step still lose evidence. Giving all six insufficient or partial positives zero credit yields a conservative 46.88% for the candidate over sixteen. The original benchmark was never overwritten. A single rescued facet is insufficient evidence for a deployment-wide ranking improvement.

## Quality and generalization

| Measure | Earlier 60 regressions | Candidate 60 regressions | Meridian baseline | Meridian candidate |
|---|---:|---:|---:|---:|
| Completed user tasks | 56/60 | 57/60 | 48/60 | 45/60 |
| Correct and complete positives | 45/47 | 46/47 | 36/48 | 33/48 |
| Relevant positives addressing the requested facts | 45/47 | 46/47 | 36/48 | 33/48 |
| Appropriate declines | 11/13 | 11/13 | 12/12 | 12/12 |
| Multi-source accuracy | 14/14 | 14/14 | 4/12 | 4/12 |
| Provider failures | 2 | 1 | 3 | 6 |

The historical 45-call schedule plus Oriole now constitute 60 regressions. The prior result is taken from the archived responses. The new 60 have no overlap with those regressions. The difference between 95% regression success and 75% Meridian success matters more than the historical score. **Meridian correctness and relevance were 68.75%**. Of the 48 positives, 41 had substantive responses. Conditional correctness among them was 33/41 (80.5%). All eight exact commands succeeded. All twelve negative questions received the right form of decline. Twelve examples cannot establish 95% population accuracy. Excluding service failures would improve the apparent result and still miss the objective.

| Final retrieval | Recall@5 before → after | Returned precision before → after | Candidate all-required multi-source |
|---|---:|---:|---:|
| Alder | 100 → 100% | 87.5 → 85.0% | 6/6 |
| Nacre | 100 → 100% | 91.7 → 91.7% | 2/2 |
| Peregrine | 100 → 100% | 83.3 → 83.3% | 4/4 |
| Oriole | 91.7 → 91.7% | 79.2 → 83.3% | 5/5 |
| Meridian | 91.7 → 91.7% | 42.8 → 41.1% | 4/12 |

A source can have several overlapping chunks. Source precision credits a distinct relevant source once. Repeated sections of a long manual can lower precision even if the sections individually contain useful facts. The Meridian candidate reached hit@3 of 100%, MRR@5 of 0.979 and nDCG@5 of 0.920. These metrics hide the missing second source. Only 40/48 positive contexts contained every expected fact span in both arms. The candidate sent 173 offline cards totaling 40,019 body characters, versus 165 and 37,419 previously. Retain this as an evaluation candidate for the controlled and reviewed hard-set gains. The precision losses and failed generalization rule out promotion. No retuning followed exposure of the holdout.

### Failure analysis

* **Ownership joins, 0/8.** All eight missing directory sources were present before ranking at positions 20, 14, 6, 8, 7, 20, 10 and 21. Four lie outside the ten-hit inspection window. Multiple related chunks from the initial manual crowd out the remainder. The shared-phrase check requires a single primary passage, and new query terms alone cannot reliably connect an unnamed owner to a queue mentioned only in the first source. All four explicit two-directory comparisons succeeded. The current mechanism is weak on an indirect relationship even when the answer exists in the pool.
* **Guard availability.** Three requests that succeeded in the paired baseline (m16, m22 and m40) failed at the guard, in addition to m10, m28 and m34. All six returned 503 before search. The recorded HTTP 400 errors did not carry the recognized JSON validation code. The candidate correctly did not treat them as eligible for a schema repair. All ten [fresh guard diagnostics](evals/release_20261213/provider-diagnostic.json) returned valid allows, so the root upstream condition is unresolved. The run does not prove that the new budget caused these rejections. Never retry an arbitrary 400 or override a missing guard decision. The remaining positive loss (m59) was a domain refusal on a technical escalation deadline. On same-document joins, just 2/8 succeeded, down from 5/8. The six misses were guard errors despite sufficient evidence in the offline control.
* **Regressions.** All nine original multi-source requests succeeded. A previously lost positive a07 succeeded in the main run but failed in the independent policy sample. The restore ticket question u03 still had a provider failure. Nacre h8 incorrectly treated missing subscription terms as a domain refusal. Oriole q7 still lacked the current restore passage. An extra archival passage did not solve it. Alder a12 and a17 gained irrelevant documents and Oriole q12 dropped an irrelevant one.
* **Claim support.** The [manual review](evals/release_20261213/review.json) found 69/69 factual claims and 56/56 inline references supported on regressions. On Meridian, strict factual support was 52/54 (96.3%) with two unsupported owner claims. Inline citation accuracy was 39/45 (86.7%). Four references appeared to support missing information and two did not establish the owner asserted. Coverage was 49/54 including metadata for commands. Three correct derived comparisons lacked references attached to the arithmetic. The prior Meridian review gave 57/66 strict support, 43/52 accurate inline references and 53/66 coverage. Scope matters. A limited statement about insufficient supplied evidence is acceptable, whereas implying absence from the full documentation is ungrounded. The [paired checks](evals/release_20261213/paired.json) verified that expected literal facts of successful answers occur in mapped cited passages. This is supplementary to reading the answers, not a general entailment test.

## Performance and recovery

Nearest-rank durations in milliseconds across all requested calls, including guard failures. First useful fact uses the first literal target substring in streamed text. Single-client API runs included model time. CPU scheduling, host memory pressure and upstream variability changed across runs. Some local verification work overlapped startup or fixture processing. Treat these as observed runs on one shared host, not a causal estimate of speedup. The 45-call p95 in the prior report was 3,825 ms. The historical row below includes Oriole for a 60-call comparison.

| Workload | p50 | p95 | p99 | Search p95 | Guard p95 | Ranking p95 | Generation p95 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Archived regressions | 1,019 | 3,247 | 6,808 | 349 | 838 | 63 | 896 |
| Candidate regressions | 3,828 | 7,424 | 10,037 | 5,256 | 1,295 | 581 | 2,203 |
| Meridian baseline | 4,179 | 6,920 | 9,610 | 3,812 | 2,413 | 924 | 1,715 |
| Meridian candidate | 3,378 | 6,175 | 8,619 | 4,625 | 926 | 803 | 627 |

Meridian missed five seconds at p95. Three additional early failures and a faster generation tail confound the apparent latency reduction. Search is the largest measured stage. Eleven regression streams had a first-token p95 of 5,837 ms and first-useful p95 of 6,024 ms, versus 1,464 and 1,496 ms previously. Meridian had 36,910 reported guard tokens on 54 successes and 20,049 generation tokens on 49 calls, versus 39,265 on 57 and 21,138 on 52. Usage is missing for rejected guard calls. Billed cost is unknown. Lower totals alone do not show better efficiency.

* [Live load](evals/release_20261213/candidate/peregrine/live-load.json) produced four correct answers in 6.42 s at width one and four in 11.00 s at width two (0.62 and 0.36 correct answers/s). This is eight observations only.
* [Sustained local test](evals/release_20261213/candidate/meridian/stress.json) used real FastAPI, local embeddings, ranking and Qdrant, with deterministic guard and generation doubles. Two clients completed 229/229 requests in 63.23 s at 3.62/s with p50/p95/p99 of 235/4,250/4,813 ms. Four completed 234/234 in 63.39 s at 3.69/s with 547/5,765/7,156 ms. CPU times were 330 and 354 seconds and sampled peak process RSS 572 and 584 MiB. This measures endpoint completion, including appropriate empty contexts. It establishes neither answer correctness nor sustained provider capacity. The four-client interval overlapped local replay startup.
* [Database reads](evals/release_20261213/candidate/alder/behavior.json) at widths one and four achieved 46.6 and 51.3 reads/s on 80-request batches. The [PostgreSQL drill](evals/release_20261213/deployment.json) started two isolated non-root API replicas, confirmed readiness, shared history and access after stopping the first API, then restored the completed turn from a dump into a separate database. This does not validate automatic PostgreSQL failover.
* [Vector restore](evals/release_20261213/candidate/meridian/recovery.json) created a fresh embedded store from the test vectors, closed it, copied a cold backup into another directory and reopened it. All 104 points matched including vector values and metadata. A real hybrid query returned the expected Junco guide first. The 1.33 s measurement includes copy, reopen, hash and query on the tiny fixture. It does not measure backup creation or distributed production recovery.

## Safety, operational controls and release gate

[PyPI](https://pypi.org/project/orjson/) still reported 3.13.0 as latest during this check. [PYSEC-2026-4403](https://osv.dev/vulnerability/PYSEC-2026-4403), [PYSEC-2026-4404](https://osv.dev/vulnerability/PYSEC-2026-4404), [PYSEC-2026-4405](https://osv.dev/vulnerability/PYSEC-2026-4405) and [PYSEC-2026-4406](https://osv.dev/vulnerability/PYSEC-2026-4406) all include it. The [machine-readable review](evals/release_20261213/dependencies.json) records the responses. The advisories concern incorrect key handling and memory safety in decoding and serialization. No fix was verified. Local Windows uses 3.12.0, also affected. Direct application JSON handling does not import orjson. LangSmith has a serialization adapter and the LangGraph SDK imports it for HTTP, streaming and errors. Installed LangSmith requires orjson on CPython, and the SDK and PostgreSQL checkpointer require at least 3.11.5. LiteLLM lists it under an optional proxy extra. The direct generation integration is not that proxy. Inventory evidence establishes a dependency risk, not which specific payloads reach a vulnerable path.

The candidate retains the release gate. Blind pinning to an older build, replacing an import globally, omitting a required package or relying on tracing flags would not establish safety. Require a verified fixed chain or a tested alternative dependency stack before promotion. Disabling remote telemetry in validation reduces data transmission. It does not remediate native code. The gate covers Python distributions. The base OS, native components and transitive build supply chain still require independent coverage. Tag CI cannot prevent manual deployment outside CI.

The [first full run](evals/release_20261213/initial-suite.xml) passed 234/235. The remaining test expected the old wording that implied absence from all documents. Its replacement checks the precise scoped decline, the insufficient-evidence outcome and that no model generated the decline. The [final suite](evals/release_20261213/final-suite.xml) passed **235/235 in 223.74 seconds**. One warning reports that local Qdrant ignores payload indexes. Recheck index performance against the intended server configuration.

Six scoped access and trace checks passed with zero unauthorized disclosures observed. These checks cover two principals, dense and hybrid retrieval, JSON and SSE, concurrent calls, changes in grants and default trace denial. The cancellation test closed the Python iterator after one token and confirmed that the failed turn stayed out of subsequent context. Fault tests covered depleted budgets, malformed responses, confirmed schema errors and generic invalid requests.

The guard sample blocked 10/10 unrelated prompts. Nine of ten ordinary technical prompts were accepted and one failed at the provider. Treat that failure separately from a policy rejection. No statistical estimate of adversarial robustness follows from this benign sample. Existing defensive suites exercise malformed decisions, policy refusals and ownership. There was no independent adversarial review or external tenant audit. Role and grant changes still require draining and restarting replicas. History isolation by grant fingerprint does not erase old transcripts or prevent reappearance after a grant set is restored.

In the local fault run a database read returned a sanitized 503, an invalid PDF raised a parse error and empty Markdown returned zero chunks. Neither changed the 16-record fixture. Controlled vector failure, provider failure and empty provider output are separate from a legitimate evidence decline. Rollout monitoring should track those conditions separately from SSE errors, incomplete streams and normal refusals. Outcome logs provide signals. A live alert receiver, escalation path, restoration SLA and production dashboards were not exercised.

Groq receives questions and potentially prior user text. Generation may receive history and authorized passages. Confirm regional, contractual, deletion and retention requirements before permitting real customer uploads. Limit log and trace access. Disable test traces and full-body observability in serving environments. The optional rate-limit URI does not supply a Redis driver or a managed service. Shared quotas, cross-replica request fairness and dedicated resource reservations require an actual infrastructure test.

## Promotion and rollback

Do not promote this build. Restrict the candidate to evaluation. For a future clean release, bind the reviewed Git revision, verified image digest, model configuration, source policy and index snapshot in one promotion record. Require the image checks, customer acceptance, restore verification and a staging workload with the same configuration. Keep a prior independently approved digest, policy and compatible index available. A previous Git commit that shares the vulnerable dependency does not qualify as a safe rollback target. Drain active streams before switching traffic. Confirm ready responses, owner boundaries, terminal stream outcomes and sample retrieval after rollback. Quarantine the release if the prior state cannot be validated. The bounded drills below do not verify a live traffic rollback.

### Verified image and scope

The [release gate](evals/release_20261213/release-gate.json) returned code 1. It matched 39 normalized application source hashes against the working tree. Of 208 installed Python distributions, orjson 3.13.0 matched all four advisories. The candidate image ID is `sha256:51ed5f14f2d9c2d1312a20f786b40481bbbe825df57d807e206ba95a25fd7655`. This local image identity is not a signed registry manifest. Linux raw ranking agreed with the corresponding local ranking stage on 20/20 test lists. The image replay ends before the selector. Final pipeline lists therefore differ on seeds 037, 038, 039, 040 and 050.

## Score and decision

[Historical check results](evals/release_20261213/score.json) · [Release gates](evals/release_20261213/decision.json) · [Original rubric](evals/independent_20261206/protocol.md)

**92/100 · Level 4 of 7, MVP Ready**, unchanged from the previous evaluation. 46/50 passed, 1 failed and 3 were unverified. Observed checks represent 96% of the weight. This classification applies to the original sample and criteria. The release assessment has 3 passes, 10 failures and 5 unverified requirements.

| Category | Weight | Five checks in original order | Grade | Weighted points |
|---|---:|---|---:|---:|
| Retrieval | 20% | PPPPF | 8/10 | 16 |
| Answer quality | 20% | PPPPP | 10/10 | 20 |
| Faithfulness | 10% | PPPPP | 10/10 | 10 |
| Agent behavior | 5% | PPPPP | 10/10 | 5 |
| Security | 10% | PPPPP | 10/10 | 10 |
| Performance | 10% | PPPPU | 8/10 | 8 |
| Reliability | 10% | PPPPP | 10/10 | 10 |
| Architecture | 5% | PPPPP | 10/10 | 5 |
| Evaluation | 5% | PPPPU | 8/10 | 4 |
| Deployment | 5% | UPPPP | 8/10 | 4 |

Each passed check earns two category points, and failed or unavailable checks earn zero. A P indicates a pass, F a failure and U an unavailable check. The original answer thresholds use the Alder synchronous subset. All nine positives succeeded and three of four negatives received appropriate declines. The 24-call Alder latency was 7.424 seconds at p95, within the old eight-second threshold. Only 3/5 unanswerable retrieval cases yielded no passages. Cost, human enterprise labels and an exact committed release remain unverified. The original framework rewards a limited policy sample and local recovery even when the image cannot ship.

The independent release gates fail. In particular, no evidence supports releasing with this vulnerable image, a 75% task completion rate, zero successful indirect owner lookups and an unverified distributed operating model. The regression score does not change this decision.

### Next engineering actions

1. Hold promotion. Verify an upstream fix or a supported alternative dependency set, rescan native and OS components, and require the exact digest and a tested rollback target.
2. Diagnose persistent guard rejections with the provider using non-sensitive request identifiers and approved diagnostics. Validate guard availability, output reliability and deadline behavior on a separate, fresh set before changing guard behavior.
3. Evaluate bounded retrieval driven by discovered entities on separate development documents. Require measurable new evidence before appending a card. Test scope-preserving lookups across long documents with repeated headings, and distinguish routing destinations from organizational owners. Treat Meridian as regression from now on.
4. Repeat the workload with reserved CPU and memory, multiple replicas, durable shared quota enforcement, deliberately interrupted connections, a managed index restore and an alert receiver. Require privacy review and independently labeled customer acceptance data before upgrading maturity.

## Reproducibility

Use a separate checkout or copy with the recorded candidate files, an existing Python 3.11 environment, the archived 197-point snapshot and cached model assets under `scratch/readiness-ir`, Docker Desktop, the prior Git commit and existing Groq access for live steps. The synthetic content is safe for this benchmark. Do not substitute proprietary documents. No keys should appear in commands. The scripts write fixed relative result paths. Keep the original evidence archive separate.

Recompute the archived assessment without new inference from the repository root in PowerShell. All five commands completed successfully on a second run. SHA-256 hashes of all top-level JSON results were unchanged. This verifies aggregation reproducibility. Fresh provider calls can yield different outcomes.

```powershell
$p = ".\.venv\Scripts\python.exe"
$r = "evals/release_20261213"
& $p "$r/analyze.py"
& $p "$r/review.py"
& $p "$r/verify_cases.py"
& $p "$r/score_release.py"
& $p "$r/decision.py"
```

Fresh data collection, including requests to the existing provider, is separate. The observer reuses the archived measurement functions. The guard and generator receive only fictional fixtures. The release gate returns a nonzero code on findings. Compare the exact application and test manifest before comparing arms.

```powershell
$env:TRUSTRAG_RESULTS_DIR = (Resolve-Path $r).Path
& $p "$r/fixture.py"
& $p "$r/adjudicate.py"
& $p "$r/selection.py"
& $p "$r/run_release.py" baseline meridian
& $p "$r/run_release.py" candidate alder nacre peregrine holdout meridian
& $p "$r/diagnose.py"
& $p "$r/seed.py"
& $p evals/remediation_20261206/checks.py tests
& $p evals/remediation_20261206/deployment.py
& $p evals/remediation_20261206/scan_image.py
& $p "$r/image.py"
```

Review new responses independently against source text, update the evidence digest and annotations in the separate evaluation copy, and rerun aggregation. The annotation script rejects changed response sets instead of silently reusing old judgments. For the archived reviews, an override records outcome, supported assertions, unsupported assertions, covered assertions, inaccurate reference count and relevance in that order. Other answers use the reviewed literal facts, source checks and explicit service or refusal signals. Command-only output uses source metadata. A strict negative needs the appropriate reason. The review treats a separately stated queue as an incidental fact. Supplying a queue in place of an owner and omitting its deadline earns no task credit.
