# Preregistered evaluation protocol

Target commit c11aebaa37467342fffd93bfb7cc4b46f7fcccbd. Freeze queries, evidence groups and expected facts before inspecting retrieval or provider outputs. Use new fictional Kubernetes operations manuals with distinct values, paraphrases, a conflicting revision, multi-document joins and background distractors. Cross-check reference phrases against original fixture documents and indexed text. Keep historical seed reproduction separate. No tuning or model-based grading.

## Scoring

Each check below earns two points when demonstrated. A failed or unavailable check earns zero toward **evidence-backed readiness**. Report unavailable checks separately and count observed checks for coverage. The weighted total is the sum of each category score times its percentage weight divided by ten. This is an acceptance score, not an estimate of an unobserved model's accuracy.

| Category (weight) | Five independently scored checks |
|---|---|
| Retrieval (20) | Final macro evidence-group recall@5 ≥ .80; hit@3 ≥ .90; nDCG@5 ≥ .75; all-required evidence on multi-source cases ≥ .75; zero passages for ≥ .75 of unanswerable queries |
| Answer quality (20) | Real provider answers at least 8 distinct queries; correctness ≥ .80 across requested answerable calls including outages; complete ≥ .80; appropriate abstention ≥ .75 on at least 3 negatives; relevance ≥ .85 in successful responses with at least 5 observations |
| Faithfulness (10) | Evidence is passed separately from system policy; out-of-range citations observable; supported factual claims ≥ .95; citation coverage ≥ .90; zero unsupported material claims in at least 8 live substantive answers |
| Agent behavior (5) | Social turn skips retrieval; technical turn retrieves; explicit referent links previous user turn; implicit elliptical follow-up resolved in retrieval input; implemented and observed multi-step decomposition on a complex turn |
| Security (10) | Both inference endpoints reject missing identity in key mode; per-owner chat and feedback isolation verified; malformed guard result stops downstream processing; enforced document ACL across principals; live policy detection and legitimate acceptance both ≥ .90 with at least 10 observations each |
| Performance (10) | Measure local query p50/p95/p99; read load at concurrency 4 succeeds ≥ .99; measured throughput increases at concurrency 4 over 1 on same read workload; real model-inclusive p95 ≤ 8 seconds across at least 20 calls; verified per-query cost and provider usage for both model stages |
| Reliability (10) | Vector failure distinguished from absent evidence; provider exception surfaced at API; failed ingest retains previous good version; malformed/empty provider generation fails explicitly; interrupted stream leaves an identifiable failed or retryable turn in durable history |
| Architecture (5) | Shared product pipeline for both routes; independently replaceable retrieval/ranking and inference boundaries; typed validation on both routes; same-grounding evidence numbering on both routes; all production chat state portable to configured multi-worker database |
| Evaluation (5) | Full suite runs at target commit; machine-readable per-query outputs; exact-input baseline replay; genuinely new independently labeled fixture; human-reviewed enterprise test set with independent claim/citation labels |
| Deployment (5) | Build or match exact committed API image inputs; real readiness HTTP 200 inside container; non-root container; automated CI gate exists; validated multi-replica failover and backup restore |

## Gates and measurement

Levels 1–3 describe components, an integrated demo and a tested reproducible prototype respectively. Level 4 also requires verified live answer correctness ≥ .80 and faithfulness ≥ .95 on the defined samples. Level 5 adds repeatable service SLOs, owner isolation and a representative workload. Level 6 adds recovery drills, operational dashboards and release controls. Level 7 adds independently verified tenant isolation and enterprise quality evidence. Use the highest fully demonstrated level.

Measure both candidate and final ranks at 1/3/5/10. Treat final depth above the configured output cap as censored. Group recall is coverage of independently required facts; chunk precision uses judged passages. Grade conditionally and with infrastructure failures visible. Record test doubles, censored samples and denominator changes. Live inference may use only newly authored, nonconfidential fixture passages and ordinary public technical questions via existing providers. Do not send repository corpus contents or sensitive prompts externally. Keep defensive controls evaluation to code inspection, existing regression tests and benign access/control/fault checks.
