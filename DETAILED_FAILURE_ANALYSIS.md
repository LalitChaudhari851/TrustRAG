# Detailed failure analysis

## Where the 32.29% came from

The hard split has 16 answerable questions and four negatives. Its 16 positives reference 21 chunk IDs. Six IDs were absent from the top 30, five fell below the absolute 0.08 floor, two fell below 80% of the top score and one passed the score tests but fell outside the top five. Seven of 21 IDs survived. **32.29% is the mean of question-level recall**, calculated as (4 complete + 2/3 on seed_039 + 1/2 on seed_040) / 16. The micro fraction is 7/21. The four negative questions have a separate denominator.

| Outcome | Frozen test IDs | Finding |
|---|---|---|
| Full ID set | 019, 020, 027, 030 | Exact wait command, background processing library, proxy and Databricks questions |
| Candidate loss only | 022, 024, 026, 028 | No expected ID reached the ranker. 024 and 028 ended with no passages |
| Filtering or top-five loss only | 021, 023, 025, 029, 039, 040 | Relative cutoff on 021 and 039, absolute floor on 023, 025 and 040, cap on 029 |
| Loss at both stages | 037, 038 | One ID missing at search and one below the floor on each |
| Negatives | 047–050 | One empty result. Three received potentially distracting passages |

Final hit@5 stayed at 37.5% while reciprocal rank@5 rose from .240 to .313. A good first passage can come at the cost of a missing second passage. The previous 15-to-30 experiment also left final recall at 32.29%. Further increases in candidate depth alone have weak evidence. [Every candidate and score](evals/post_migration_20261212/seed.json) · [Earlier depth experiment](evals/remediation_20261206/candidate-depth-test.json)

### The labels limit the conclusion

All IDs resolved in the 197-point local snapshot. Only 21/50 reference quotes across development and test appeared as whitespace- and case-normalized substrings anywhere in the index. On the hard split, 6/20 matched. Substring failure can reflect wording, formatting or chunk boundaries. It merits investigation before interpreting any score as factual coverage.

- **seed_026** asks for the scheduler's responsibility. The designated slide describes etcd. Rank one is the kube-scheduler section. Treat the failed ID check as a label issue pending independent content review.
- **seed_024 and seed_038** designate “Advantages of VPA” for Apache Bench. One returned no passages. The other returned HPA and testing sections. One mislabeled source can penalize multiple questions.
- **seed_021** compares two concepts. The sole designated chunk explains completions. This label is insufficient to establish both concepts. **seed_027** receives full credit for a list of node components, while a different returned section is specifically about kube-proxy.
- **seed_039** has alternative sufficient sets. It recovered one valid pair while losing one of three candidate IDs. For the four test multi-hop queries, complete union coverage is 0/4 and sufficient-set coverage is 1/4. A question with interchangeable evidence should be measured both ways.

No labels were changed. Frozen-ID recall and binary nDCG below measure agreement with these references. The repository's historical graded nDCG uses separate relevance gains. New label review should examine the original source, current chunks and alternative evidence before identifying a retrieval regression. [Gold and returned sections](evals/post_migration_20261212/label-sections.json) · [Frozen data](evals/data/retrieval_golden_seed_v1.json)

## Retrieval results

| Cohort | Positive / negative | All multiple IDs or sources | All linked or labeled hops | Empty negatives | Search ms p50 / p95 / p99 | Rank ms p50 / p95 / p99 |
|---|---:|---:|---:|---:|---:|---:|
| Alder | 20 / 5 | 6/6 | 3/3 | 3/5 | 398.0 / 952.6 / 1570.8 | 13.5 / 45.0 / 282.8 |
| Nacre | 6 / 3 | 0/2 | 0/1 | 3/3 | 729.1 / 2112.2 / 2112.2 | 26.4 / 548.3 / 548.3 |
| Peregrine | 9 / 3 | 2/4 | 0/2 | 1/3 | 867.1 / 1392.7 / 1392.7 | 31.5 / 607.8 / 607.8 |
| Seed dev | 24 / 6 | 1/7 | 1/6 | 3/6 | 212.3 / 645.5 / 50801.7 | 115.6 / 433.1 / 497.0 |
| Seed test | 16 / 4 | 0/4 | 0/4 | 1/4 | 338.5 / 5346.5 / 5866.5 | 117.8 / 1641.8 / 2084.9 |

The dev p99 includes a 50.8-second first search during local initialization. Fixture search times include local embedding and Qdrant calls. The single-sample extremes are sensitive to cold start and competing work. The 20 final hard-test lists matched the separately built Linux image and the migration archive. [Linux replay](evals/post_migration_20261212/image-ranking.json)

| Cohort | Stage | K | Recall | P/K | Hit | RR | nDCG | Returned precision |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Alder | raw | 1 | 0.8000 | 0.9500 | 0.9500 | 0.9500 | 0.9500 | 0.9500 |
| Alder | raw | 3 | 1.0000 | 0.4333 | 1.0000 | 0.9750 | 0.9775 | 0.4333 |
| Alder | raw | 5 | 1.0000 | 0.2600 | 1.0000 | 0.9750 | 0.9775 | 0.2600 |
| Alder | raw | 10 | 1.0000 | 0.1300 | 1.0000 | 0.9750 | 0.9775 | 0.1300 |
| Alder | final | 1 | 0.8500 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| Alder | final | 3 | 1.0000 | 0.4333 | 1.0000 | 1.0000 | 1.0000 | 0.9000 |
| Alder | final | 5 | 1.0000 | 0.2600 | 1.0000 | 1.0000 | 1.0000 | 0.9000 |
| Alder | final | 10 | 1.0000 | 0.1300 | 1.0000 | 1.0000 | 1.0000 | 0.9000 |
| Nacre | raw | 1 | 0.8333 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| Nacre | raw | 3 | 1.0000 | 0.4444 | 1.0000 | 1.0000 | 0.9866 | 0.4444 |
| Nacre | raw | 5 | 1.0000 | 0.2667 | 1.0000 | 1.0000 | 0.9866 | 0.2667 |
| Nacre | raw | 10 | 1.0000 | 0.1333 | 1.0000 | 1.0000 | 0.9866 | 0.2222 |
| Nacre | final | 1 | 0.8333 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| Nacre | final | 3 | 0.8333 | 0.3333 | 1.0000 | 1.0000 | 0.8710 | 0.9167 |
| Nacre | final | 5 | 0.8333 | 0.2000 | 1.0000 | 1.0000 | 0.8710 | 0.9167 |
| Nacre | final | 10 | 0.8333 | 0.1000 | 1.0000 | 1.0000 | 0.8710 | 0.9167 |
| Peregrine | raw | 1 | 0.6667 | 0.8889 | 0.8889 | 0.8889 | 0.8889 | 0.8889 |
| Peregrine | raw | 3 | 0.8889 | 0.4074 | 1.0000 | 0.9444 | 0.8641 | 0.4074 |
| Peregrine | raw | 5 | 1.0000 | 0.2889 | 1.0000 | 0.9444 | 0.9168 | 0.2889 |
| Peregrine | raw | 10 | 1.0000 | 0.1444 | 1.0000 | 0.9444 | 0.9168 | 0.2064 |
| Peregrine | final | 1 | 0.6667 | 0.8889 | 0.8889 | 0.8889 | 0.8889 | 0.8889 |
| Peregrine | final | 3 | 0.8889 | 0.4074 | 1.0000 | 0.9444 | 0.8730 | 0.8333 |
| Peregrine | final | 5 | 0.8889 | 0.2444 | 1.0000 | 0.9444 | 0.8730 | 0.8333 |
| Peregrine | final | 10 | 0.8889 | 0.1222 | 1.0000 | 0.9444 | 0.8730 | 0.8333 |
| Seed dev | raw | 1 | 0.4028 | 0.5000 | 0.5000 | 0.5000 | 0.5000 | 0.5000 |
| Seed dev | raw | 3 | 0.6875 | 0.2778 | 0.7917 | 0.6250 | 0.5934 | 0.2778 |
| Seed dev | raw | 5 | 0.7431 | 0.1833 | 0.8333 | 0.6354 | 0.6197 | 0.1833 |
| Seed dev | raw | 10 | 0.7986 | 0.1083 | 0.8333 | 0.6354 | 0.6454 | 0.1083 |
| Seed dev | final | 1 | 0.4028 | 0.5000 | 0.5000 | 0.5000 | 0.5000 | 0.5000 |
| Seed dev | final | 3 | 0.5833 | 0.2361 | 0.7083 | 0.5903 | 0.5330 | 0.2986 |
| Seed dev | final | 5 | 0.6875 | 0.1667 | 0.7917 | 0.6090 | 0.5781 | 0.2868 |
| Seed dev | final | 10 | 0.6875 | 0.0833 | 0.7917 | 0.6090 | 0.5781 | 0.2868 |
| Seed test | raw | 1 | 0.1250 | 0.1250 | 0.1250 | 0.1250 | 0.1250 | 0.1250 |
| Seed test | raw | 3 | 0.3229 | 0.1458 | 0.3750 | 0.2396 | 0.2530 | 0.1458 |
| Seed test | raw | 5 | 0.3750 | 0.1125 | 0.3750 | 0.2396 | 0.2809 | 0.1125 |
| Seed test | raw | 10 | 0.4063 | 0.0625 | 0.4375 | 0.2465 | 0.2924 | 0.0625 |
| Seed test | final | 1 | 0.2188 | 0.2500 | 0.2500 | 0.2500 | 0.2500 | 0.2500 |
| Seed test | final | 3 | 0.3229 | 0.1458 | 0.3750 | 0.3125 | 0.2984 | 0.2396 |
| Seed test | final | 5 | 0.3229 | 0.0875 | 0.3750 | 0.3125 | 0.2984 | 0.2229 |
| Seed test | final | 10 | 0.3229 | 0.0437 | 0.3750 | 0.3125 | 0.2984 | 0.2229 |


Rows include positives only. Recall is macro coverage of required IDs or fixture sources. P/K divides distinct relevant hits by requested depth, so a single correct passage yields .20 at five. Returned precision divides by actual returned length, with empty lists scoring zero. It estimates context precision. Context recall equals recall at the served depth. Hit@1 is the top-passage relevance proxy. RR is mean reciprocal rank truncated at K. Binary nDCG uses log base two. The five-passage cap censors final @10. For fixtures the archived observer records the **last** search on an adaptive request. The measured live input trace identifies the initial search on a19.

a19 started with mirror.txt and build-noise.md. The additional clause search reversed those two and recovered the missing literal. Both top-five sets contain the two required sources. The other source-level tests use one search. Stage times from the offline fixture runner reflect its last observed call. Live totals add all calls. [Aggregates](evals/post_migration_20261212/retrieval-summary.json) · [Alder input trace](evals/post_migration_20261212/alder/live.json)

## Live failures and counterexamples

| Case | Outcome | Evidence and attribution |
|---|---|---|
| Alder u03 | Service failure on a negative | A guard call raised BadRequestError. The API answered HTTP 200 with a temporary safety failure, skipped retrieval and generation, and exposed the outcome as blocked. The upstream cause is unavailable. Count as a task failure. |
| Nacre h3 | Refusal | Handover identified Lumen. The initial search placed routing.html third. The final context lacked routing.html with Team Opal. The question had no explicit numeric or quoted anchor for a recovery search. |
| Nacre h5 | Refusal | The Nacre deployment passage survived. The Sable comparison needed unrelated.pptx, which was first before reranking. The generator could not ground both replica counts. |
| Nacre h8 | Wrong refusal reason | Missing subscription price prompted a domain refusal. This is conservative handling. Under the original convention it fails the requested explanation. Treating pricing as out-of-domain would add one negative success. |
| Peregrine p02 | Unnecessary refusal | collector.md was first and contains the requested spool command. The generated answer declined. The command-only pattern also misses “only the exact command”. This explains absent formatting enforcement. The reason for the model's refusal is unobserved. |
| Peregrine p04 | Refusal | The collector identifies the destination but ownership is in index.html. That file ranked fifth in raw search and disappeared from final context. |
| Peregrine p05 | Incomplete | The first card supports the ochre spool. The same fifth-ranked file with 41 hours was discarded. The answer correctly identified the spool and then cited the collector for missing retention information. An individual card cannot establish absence across the documentation. |
| Peregrine p12 repeats | Two refusals in the separate load probe | The isolated run answered silver ledger. Both load runs had probe.pdf and declined. This is outcome variability under repetition at both widths. Concurrency as a cause is unproven. |

The two missed Peregrine joins need the related document identified by a concept in the first document. The API only schedules one extra search after a narrow split on “and” followed by specific interrogatives and a missing literal. It cannot generally use a discovered relationship to request the next document. p07 and p08 succeeded because both documents already survived. [Holdout](evals/post_migration_20261212/holdout.json) · [Peregrine answers](evals/post_migration_20261212/peregrine/live.json) · [Nacre answers](evals/post_migration_20261212/nacre/live.json) · [Load repeats](evals/post_migration_20261212/peregrine/live-load.json)

## What the failure counts mean

All 45 scheduled requests remained in the denominator. Four in-scope refusals, one partial answer, one guard outage and one negative with the wrong explanation account for all seven failures. Correct abstention on a missing fact can coexist with low retrieval abstention. On u01 and u02 the API supplied plausible passages without the required facts and generation declined. The hard split was evaluated locally for retrieval alone. No end-to-end accuracy number for the repository corpus is implied.
