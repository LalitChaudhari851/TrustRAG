# TrustRAG v1.0 | Security audit

14 December 2026 · [Release decision](FINAL_VALIDATION_REPORT.md) · [Candidate evidence](evals/final_v1/)

**Do not approve private AWS, public or enterprise deployment.** The four original orjson advisories are absent from the rebuilt runtimes. Both images retain unresolved Debian findings. This is a defensive code review and local validation with synthetic inputs. It confers no external certification.

## Dependency investigation

[PYSEC-2026-4403](https://osv.dev/vulnerability/PYSEC-2026-4403), [4404](https://osv.dev/vulnerability/PYSEC-2026-4404), [4405](https://osv.dev/vulnerability/PYSEC-2026-4405) and [4406](https://osv.dev/vulnerability/PYSEC-2026-4406) concern orjson handling of JSON data. At review time [PyPI](https://pypi.org/project/orjson/) and the [version snapshot](evals/final_v1/available.json) showed 3.13.0 with no verified fixed upstream release. Downgrading or removing a required transitive distribution would not establish safety.

The previous production graph required orjson through LangSmith and the PostgreSQL checkpointer. The [replacement metadata](evals/final_v1/alternatives.json) and [production pins](requirements-prod.txt) use the supported dependency chain with meteorjson. LangSmith moved from 0.14.4 to 0.16.12, PostgreSQL checkpoint from 3.2.0 to 3.3.0, SQLite checkpoint from 3.1.2 to 3.2.0 and LiteLLM from 1.113.0 to 1.113.4. Explicit pins include langgraph-sdk 0.4.17, langchain-text-splitters 1.2.0 and meteorjson 3.13.0. The UI uses Streamlit 1.68.0 with Pillow 13 and does not request optional orjson extras.

Neither runtime inventory contains orjson. The API uses meteorjson through its dependencies without import aliases. [Trail of Bits](https://blog.trailofbits.com/2026/12/10/unpatched-critical-vulnerabilities-in-orjson/) commits to security maintenance only through **31 May 2027**. Reassess the supported path before that date and re-run the complete gate on any change. Long-term maintenance remains a risk.

## Scan evidence

| Scope | Result | Interpretation |
|---|---|---|
| Existing workstation | [280 installed entries](evals/final_v1/workstation-before.json), 174 raw pip-audit matches across 13 packages, 136 distinct package/advisory pairs | Dependency consistency alone missed these issues. Includes orjson, diskcache, Ragas, filelock and Pillow. The research environment was left intact. Never deploy it. |
| Rebuilt API | [206 distributions](evals/final_v1/api-inventory.json), [zero OSV matches](evals/final_v1/api-gate.json), no missing or incompatible required distributions | Original release check passed. |
| Rebuilt UI | [37 distributions](evals/final_v1/ui-inventory.json), [zero OSV matches](evals/final_v1/ui-gate.json), no missing or incompatible required distributions | UI-specific inventory required. |
| Initial candidate | [API](evals/final_v1/before-trim/api-rootfs.json) and [UI](evals/final_v1/before-trim/ui-rootfs.json) | 3,541 and 343 Debian package/advisory rows respectively. Trivy also found nine bundled Python findings per image. |
| Final API | [Trivy filesystem](evals/final_v1/api-rootfs.json) | 350 Debian rows across 169 IDs. 2 critical, 69 high, 143 medium, 120 low, 16 unknown. Zero Python findings. |
| Final UI | [Trivy filesystem](evals/final_v1/ui-rootfs.json) | 343 Debian rows across 169 IDs. 2 critical, 69 high, 138 medium, 118 low, 16 unknown. Zero Python findings. |
| Git and snapshot | [Gitleaks](evals/final_v1/secrets.json), [source classification](evals/final_v1/triage.json) | Alerts retained for review. No confirmed active credential in inspected matches. |

Bundled certifi 2026.6.17, urllib3 2.7.0, msgpack 1.1.2 and setuptools 70.3.0 were present inside pip 26.2 even where newer standalone packages were installed. The runtime has no installer requirement. Both builds check dependencies first, then uninstall pip. The API also purges build compilers and their unused dependencies and upgrades OS packages. The remaining runtime inventories were rechecked using installed metadata and the existing fail-closed OSV logic. Earlier build layers and build caches remain sensitive. The final scan evaluates the installed filesystem, not the security of every historical layer.

The Trivy 0.69.3 database was updated at 01:16 UTC on 14 December. Counts include multiple binaries associated with one source package and overlapping IDs between images. No remaining row included a fixed version for this distribution. That is a release risk and does not establish exploitability.

- Debian marks [CVE-2025-7458 in SQLite](https://security-tracker.debian.org/tracker/CVE-2025-7458) vulnerable on Bookworm. The issue assumes control over SQL expressions. The API does not intentionally expose arbitrary SQL. Keep it unresolved.
- Debian [tracks CVE-2023-45853](https://security-tracker.debian.org/tracker/CVE-2023-45853) against zlib and notes that affected MiniZip code is not built from that Bookworm source. This lowers the apparent relevance. The raw critical alert is preserved.
- Before public exposure, evaluate a supported patched base, test all native and ML dependencies, rebuild, scan, and document package applicability with an accountable reviewer. Keep the OSV and container gates active. No scanner exceptions were added.

## Focused Debian release review

[Debian](https://www.debian.org/releases/) lists Bookworm under LTS through June 2028 and Trixie as stable. We evaluated one [official Python](https://hub.docker.com/_/python) replacement using Python 3.11 on amd64 and the original Trivy 0.69.3 database. Both alternative profiles applied available Debian updates. The API profile included libgomp1. See the [pinned image, recipes, database timestamp and raw results](evals/final_v1/base-comparison.json).

| OS package scope | Critical rows | High rows | Distinct high IDs | All rows | Fixed versions offered |
|---|---:|---:|---:|---:|---:|
| Bookworm 12.15, existing API | 2 | 69 | 23 | 350 | 0 |
| Bookworm 12.15, existing UI | 2 | 69 | 23 | 343 | 0 |
| Trixie 13.8, patched API base | 0 | 47 | 11 | 197 | 0 |
| Trixie 13.8, patched UI base | 0 | 47 | 11 | 190 | 0 |

Bookworm has 14 Kerberos IDs across four binary packages, accounting for 56 high rows. Four other high rows concern SQLite. Trixie installed SQLite 3.46.1-7+deb13u2 and zlib 1:1.3.dfsg+really1.3.1-1+deb13u1. Neither original critical ID appeared. Four util-linux IDs across nine binaries account for 36 of the 47 Trixie high rows. Five high IDs appeared on Trixie that were absent at high severity on Bookworm. Debian confirms different distribution applicability for [CVE-2026-76642](https://security-tracker.debian.org/tracker/CVE-2026-76642) and [CVE-2026-78408](https://security-tracker.debian.org/tracker/CVE-2026-78408). [SQLite findings](https://security-tracker.debian.org/tracker/CVE-2026-119373) also remain. Non-root processes and dropped capabilities limit some exposure. No finding was suppressed or independently demonstrated exploitable.

**Retain the tested Bookworm Dockerfiles under release hold.** The alternative fails the existing high/critical threshold at the OS layer alone. Its complete application and Python dependencies were therefore not qualified. Reconsider when a supported base can pass the existing gates. Rebuild both complete images, rescan and repeat runtime checks before changing this decision.

To reproduce after the validation report's Trivy database preparation, run `python evals/final_v1/compare_base.py`. Check the local database timestamp against the saved Bookworm scan before comparing a later run. The initial archive scan required a writable cache. The successful run kept that cache in memory and mounted the advisory database read-only.

## Application controls and residual risks

| Risk | Review evidence and changes | Residual exposure |
|---|---|---|
| High · identity and access | [Auth](app/api/auth.py) uses constant-time key comparisons. [Policy](app/api/document_access.py) binds fingerprints to subjects and source grants. Qdrant prefilters and application checks constrain evidence. Chat and feedback enforce ownership. Missing-key and restricted-source paths were exercised. | Anonymous mode trusts identity hints. Shared mode grants collection-wide access. Never deploy either demo shortcut to multiple users. No independent tenant or revocation certification. |
| High · content and traces | Eval traces, graph rendering and remote telemetry are off in Compose. Guard errors, startup warnings, validation responses and reviewed exception logs no longer echo raw content. Protected routes use no-store headers. | Documents and conversations remain sensitive at rest and in provider requests. Filenames, SDK diagnostics and administrator access require review. No guarantee against malicious documents or indirect injection. |
| High · guard and stream failure | Retained fail-closed checks and scoped evidence handling. Clients distinguish terminal failures and interrupted responses. Targeted tests cover refusal text, malformed streams, missing completion and rate limiting. | Provider errors and false refusals remain possible. A missing terminal result can follow already displayed text. |
| Medium · ingress and browser | Explicit CORS configuration rejects wildcard startup. Bounded question, thread and feedback fields, generic 422, correlation IDs, redirect refusal and loopback-only cleartext backend. UI receives reviewer credentials only in the Compose profile. | The peer-IP limiter can aggregate clients. No public ingress, distributed throttling, external identity, browser security review or full request body limits were validated. |
| High · storage | Restricted mode requires policy configuration. Readiness checks the index and reads chat storage. Unavailable configured remote Qdrant fails closed in authenticated mode. Local PostgreSQL restore was tested. | Local files depend on host permissions and encryption. The test DB uses an isolated trust fixture. Remote TLS, HA, deletion and retention controls require independent validation. |
| Medium · container and supply chain | Non-root processes, dropped capabilities, no new privileges, allowlisted build contexts, read-only policy and a dedicated volume. Docker's AUTH_MODE warning concerns the literal mode name apikey. No actual key is embedded there. | Docker administrators can read environment secrets. Base tags, transitive dependencies and downloaded model revisions need provenance and drift checks. |

## Secrets and publication

The history scan covered 28 commits on all local refs and returned 53 generic alerts. The 801-file review snapshot returned 59. The six additional matches are SHA-256 source hashes in the two new API inventories, matched against the application files. The snapshot contains 47 file-hash alerts, eight evaluation rows containing UUIDs, two redaction fixtures and two notebook guard inputs. No values are printed in the summary. Local env files, private deployment files, databases, Streamlit secrets and scratch data are excluded. Gitleaks exited 1 on both scans. No allowlist or history rewrite was applied. Repeat on the staged tree before publication and rotate any subsequently confirmed credentials at their issuer.

The [validation report](FINAL_VALIDATION_REPORT.md) records commands and scope. Security closure requires reviewer sign-off on the exact staged tree, container findings, provider data handling and the deployment boundary.
