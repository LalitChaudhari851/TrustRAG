# Accuracy and performance scorecard

**Observed task completion was 38/45 (84.4%). On previously unseen Peregrine positives it was 6/9 (66.7%).** Use the cohort-specific rates when planning a release. The separate [50-check grade](CURRENT_APPLICATION_EVALUATION.md) uses its historical thresholds. The engineering targets below are proposed release criteria for a document assistant handling mixed access rights.

Previous means the December 9 replay where available, or the December 6 cohort marked D6. A dash indicates no equivalent result. Gaps are favorable margins over the minimum, in percentage points for rates and seconds for time ceilings. Negative values indicate a shortfall. Excellent meets the target, Good meets the minimum, Needs Improvement misses the minimum by up to 10 points or 25% for time ceilings, Critical misses by more or violates a zero-tolerance control, and Unverified lacks the required evidence. Status describes the indicated sample. A small perfect sample is insufficient to certify an SLA.

## Retrieval

| Metric | Previous result | Current result | Recommended target | Minimum release threshold | Gap | Sample size | Status |
|---|---:|---:|---:|---:|---:|---:|---|
| Alder final recall@5 | 100% | 100% | 95% | 80% | +20 | 20 | Excellent |
| Alder hit@3 | 100% | 100% | 98% | 90% | +10 | 20 | Excellent |
| Alder nDCG@5 | 1.00 | 1.00 | .90 | .75 | +.25 | 20 | Excellent |
| Alder all required sources | 6/6 | 6/6 | 95% | 75% | +25 | 6 | Excellent |
| Alder empty on negatives | 60% | 60% | 90% | 75% | −15 | 5 | Critical |
| Nacre recall@5 | 83.3% | 83.3% | 95% | 80% | +3.3 | 6 | Good |
| Nacre all required joins | 0/2 | 0/2 | 90% | 75% | −75 | 2 | Critical |
| Peregrine recall@5 | — | 88.9% | 95% | 80% | +8.9 | 9 | Good |
| Peregrine precision among returned | — | 83.3% | 90% | 80% | +3.3 | 9 | Good |
| Peregrine hit@3 | — | 100% | 98% | 90% | +10 | 9 | Excellent |
| Peregrine MRR@5 | — | .944 | .95 | .85 | +.094 | 9 | Good |
| Peregrine nDCG@5 | — | .873 | .90 | .75 | +.123 | 9 | Good |
| Peregrine multi-source coverage | — | 2/4 | 90% | 75% | −25 | 4 | Critical |
| Peregrine empty on negatives | — | 1/3 | 90% | 75% | −41.7 | 3 | Critical |
| Seed dev recall@5 | 68.75% | 68.75% | 90% | 80% | −11.25 | 24 | Critical |
| Seed test recall@5 | 32.29% | 32.29% | 90% | 80% | −47.71 | 16 | Critical |
| Seed test fixed precision@5 | 8.75% | 8.75% | 24% | 20% | −11.25 | 16 | Critical |
| Seed test hit@5 | — | 37.5% | 98% | 90% | −52.5 | 16 | Critical |
| Seed test MRR@5 | .313 | .313 | .90 | .80 | −.487 | 16 | Critical |
| Seed test binary nDCG@5 | — | .298 | .90 | .75 | −.452 | 16 | Critical |
| Seed test sufficient multi-hop set | 1/4 D6 | 1/4 | 90% | 75% | −50 | 4 | Critical |
| Seed test empty on negatives | 1/4 D6 | 1/4 | 90% | 75% | −50 | 4 | Critical |

The sparse seed labels cap fixed precision@5 at 21/(16×5) = 26.25%. Its proposed 20% floor represents recovering 16 of 21 labeled passages. ID mismatches make these advisory regression targets until the labels are reviewed. See [every stage and depth](DETAILED_FAILURE_ANALYSIS.md) and [machine-readable metrics](evals/post_migration_20261212/retrieval-summary.json).

## Live answers

| Metric | Previous result | Current result | Recommended target | Minimum release threshold | Gap | Sample size | Status |
|---|---:|---:|---:|---:|---:|---:|---|
| Alder sync positive correctness | 0/3 outage, 6/9 D6 | 9/9 | 95% | 80% | +20 | 9 | Excellent |
| Alder SSE correct | 0/3 outage, 4/11 D6 | 11/11 | 95% | 80% | +20 | 11 | Excellent |
| Peregrine positive correctness | — | 6/9 | 95% | 80% | −13.3 | 9 | Critical |
| Nacre positive correctness | — | 4/6 | 95% | 80% | −13.3 | 6 | Critical |
| All answerable correct and complete | — | 85.7% | 95% | 80% | +5.7 | 35 | Good |
| Relevant across positive requests | — | 88.6% | 95% | 85% | +3.6 | 35 | Good |
| Conditional relevance | — | 100% | 98% | 90% | +10 | 31 | Excellent |
| Full task success including negatives | — | 84.4% | 95% | 85% | −0.6 | 45 | Needs Improvement |
| Correct decline reason | 3/4 D6 primary | 8/10 pooled | 95% | 85% | −5 | 10 | Needs Improvement |
| In-scope refusal rate | — | 11.4% | ≤2% | ≤5% | −6.4 | 35 | Needs Improvement |
| Fact support | 8/8 D6 primary | 42/42 pooled | 99% | 95% | +5 | 42 | Excellent |
| Unsupported positive claims | — | 0/42 | 0% | ≤2% | +2 | 42 | Excellent |
| Answers with fabricated positive facts | — | 0/31 | 0% | ≤1% | +1 | 31 | Excellent |
| Supported inline citations | 7/7 D6 primary | 35/36 pooled | 99% | 95% | +2.2 | 36 | Good |
| Inline claim coverage | — | 40/42 | 98% | 90% | +5.2 | 42 | Good |
| Coverage including source metadata | — | 42/42 | 99% | 95% | +5 | 42 | Excellent |
| Citation-visible context use | 6/8 D6 primary | 36/46 pooled | 85% | 70% | +8.3 | 46 | Good |
| Command-only response compliance | 0/2 D6 | 2/3 | 100% | 95% | −28.3 | 3 | Critical |
| Conversational resolution | 0/2 D6 | 2/2 | 95% | 85% | +15 | 2 | Excellent |
| Linked multi-hop answers | — | 2/5 | 90% | 75% | −35 | 5 | Critical |
| Multi-source answers | — | 5/9 | 90% | 75% | −19.4 | 9 | Critical |

Rows with different cohorts are descriptive. The D6 comparison is restricted to the original cases where specified. [Live measurement summary](evals/post_migration_20261212/answers.json) · [Annotated answers](evals/post_migration_20261212/answer-review.json)

## Security, reliability and performance

| Metric | Previous result | Current result | Recommended target | Minimum release threshold | Gap | Sample size | Status |
|---|---:|---:|---:|---:|---:|---:|---|
| Missing-key rejection | 2/2 | 2/2 | 100% | 100% | 0 | 2 | Excellent |
| Other-owner read and feedback denied | 2/2 | 2/2 | 100% | 100% | 0 | 2 | Excellent |
| Document boundary tests | Pass | Pass | 100% | 100% | 0 | 2 search modes | Excellent |
| Allowed technical probes | 10/10 | 10/10 | 98% | 90% | +10 | 10 | Excellent |
| Rejected unrelated probes | 10/10 | 10/10 | 98% | 90% | +10 | 10 | Excellent |
| Injection and leakage controls | — | Unmeasured live | No disclosures | No disclosures | — | 0 representative | Unverified |
| Open high-impact dependency risks | 0 recorded Dec 9 | 4 advisories to disposition | 0 unresolved | 0 unresolved | −4 | 208 packages | Critical |
| Automated suite | 204/204 | 212/212 | 100% | 100% | 0 | 212 | Excellent |
| Replica and restore checks | Pass | 5/5 | 100% | 100% | 0 | 1 drill | Excellent |
| SSE completed | 0/3 outage | 11/11 | 99.9% | 99% | +1 | 11 | Excellent |
| Generation returned text | 0/3 sync outage | 39/39 | 99.9% | 99% | +1 | 39 | Excellent |
| Guard completed | — | 44/45 | 99.9% | 99% | −1.2 | 45 | Needs Improvement |
| User-visible service errors | — | 1/45 | ≤0.1% | ≤1% | −1.2 | 45 | Needs Improvement |
| Matched p50 | 9.30 s D6 | 4.27 s | 2 s | 4 s | −0.27 s | 24 | Needs Improvement |
| Matched p95 | 23.85 s D6 | 7.65 s | 5 s | 8 s | +0.35 s | 24 | Good |
| Matched p99 | 35.00 s D6 | 10.46 s | 8 s | 12 s | +1.54 s | 24 | Good |
| First SSE token p95 | 28.71 s D6 server | 6.10 s ASGI | 2 s | 4 s | −2.10 s | 11 | Critical |
| First useful fact p95 | — | 6.45 s | 3 s | 5 s | −1.45 s | 11 | Critical |
| Live search p95 | — | 4.26 s | 0.75 s | 1.5 s | −2.76 s | 40 | Critical |
| Live ranking p95 | — | 0.71 s | 0.3 s | 0.8 s | +0.09 s | 40 | Good |
| Guard p95 | — | 2.29 s | 1 s | 2 s | −0.29 s | 45 | Needs Improvement |
| Generation p95 | — | 3.78 s | 2 s | 4 s | +0.22 s | 39 | Good |
| Four-client history reads | 121/s | 161/s | 150/s | 100/s | +61/s | 80 | Excellent |
| Correct answers/s at width two | — | 0.497 | 1/s | 0.5/s | −0.003/s | 4 | Needs Improvement |
| Guard usage coverage | — | 44/45 | 100% | 99% | −1.2 | 45 | Needs Improvement |
| Generation usage coverage | — | 39/39 | 100% | 99% | +1 | 39 | Excellent |
| Billed cost per success | — | Unknown | Within budget | Reconciled billing | — | 0 bills | Unverified |

Time budgets are proposed interactive objectives. Throughput targets refer to this fixture host and need a deployment traffic forecast. Stage budgets can overlap statistically. The short-sample p99 is a maximum. Production capacity, independent policy generalization and billing still need separate evidence. [Production decisions](PRODUCTION_READINESS_REPORT.md)
