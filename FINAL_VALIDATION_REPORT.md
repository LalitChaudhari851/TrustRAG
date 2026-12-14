# TrustRAG v1.0 | Final validation and release decision

14 December 2026 · Review candidate based on `d2b63bb` · [Maintenance record](FINAL_CODE_CLEANUP_REPORT.md) · [Security audit](FINAL_SECURITY_AUDIT.md) · [Evidence](evals/final_v1/)

## Decision

| Scope | Decision | Conditions |
|---|---|---|
| Local development | **Ready for controlled development** | Use a fresh environment or the reviewed containers, loopback only and fictional inputs. Keep the historical workstation isolated. |
| Private AWS evaluation | **Not approved** | The release images and patched Debian 13 profiles fail the container threshold. Require passing gates, explicit authorization, private SSM access, a named reviewer, restricted grants, encrypted state, budget limits, approved fictional or non-sensitive data and a host-specific restore and canary check. No public listeners. |
| Public portfolio service | **Blocked** | Unresolved container advisories, static identity, limited quotas, external model disclosure and untested public ingress. A reviewed code portfolio can explain the system without offering a public endpoint. |
| Enterprise production | **Blocked** | Also needs identity lifecycle, independent tenant and security review, retention controls, measured capacity, availability, incident response and tested recovery objectives. |

**Maturity remains MVP, level 4 of 7.** The [previous 92/100](GENERALIZATION_AND_RELIABILITY.md) combines weighted engineering acceptance criteria. The historical Atlas answer result was 52/55 (94.55%) and task success was 60/64 (93.75%). The review added no accuracy benchmark. No new score is claimed. See [limitations](KNOWN_LIMITATIONS.md) and the [AWS plan](AWS_DEPLOYMENT_GUIDE.md).

## Measured validation

| Check | Result and evidence |
|---|---|
| Automated regression | [249 passed](evals/final_v1/final-suite.xml), zero failed, skipped or errored in 1,254.54 s on the existing Windows Python environment. Compared test class/name multisets with [the prior suite](evals/generalization_20261213/final-suite.xml). All 241 remain. [Eight additions](tests/test_v1_security.py) cover privacy, CORS, lifecycle, readiness and manifests. One warning about payload indexes having no effect in local Qdrant. |
| Builds and dependency checks | Both Docker builds completed with pip check before installer removal. [API](evals/final_v1/api-inventory.json) and [UI](evals/final_v1/ui-inventory.json) report UID 10001 and 10002, no unresolved active distribution requirements and matching normalized SHA-256 hashes for 40 backend Python files and the UI entrypoint. |
| Ingestion, retrieval and authorization | [Candidate image smoke](evals/final_v1/live.json) used two fictional TXT documents with a single allowed source. Two passes left two points. Liveness 200, empty readiness 503, indexed readiness 200, missing key 401. Neither response included the excluded source, its marker or an evaluation trace. |
| Live provider | Real LiteLLM 1.113.4 and Groq calls with qwen/qwen3.8-27b and openai/gpt-oss-20b guard. Synchronous answer gave 37 hours and streaming gave TCP 7447, both citing the allowed evidence. Generated outcomes, an SSE done and one persisted thread. TestClient used the application routes inside the image. Two facts are a smoke test only. |
| Compose and UI | [Offline rehearsal](evals/final_v1/compose-smoke.json) validated private bindings and separation in the base config. The isolated override disabled published ports and internet access. CLI ingestion and both container health checks passed. Requests from the UI container returned 200 on /ready and 401 on /config without a key. [Streamlit AppTest](evals/final_v1/ui-smoke.json) used a stub to test good, interrupted, malformed and rate-limited SSE, identity reset and redirect refusal. No manual cross-browser claim. |
| Persistence and recovery | [Two APIs and PostgreSQL 16](evals/final_v1/deployment.json) passed readiness, shared history, stopping one API and pg_dump/pg_restore of a completed turn into a new database. [Rebuild comparison](evals/final_v1/rebuild.json) confirms identical runtime configuration and filesystem layers despite differing build IDs. No managed database or AWS restore was tested. |
| Python release gate | [API](evals/final_v1/api-gate.json) 206 packages and [UI](evals/final_v1/ui-gate.json) 37 packages, zero findings, exit 0 on both. Neither contains orjson. |
| Container release review | **Fail.** Trivy reports 350 Debian rows on API and 343 on UI. Each has 2 critical and 69 high rows. Both final Python sections are empty. See [risk interpretation](FINAL_SECURITY_AUDIT.md). |
| Secret review | [Raw counts](evals/final_v1/secrets.json) and [classification](evals/final_v1/triage.json) retain 59 snapshot and 53 history alerts. This snapshot predates the release addendum and CI subset XML. The final index scan is recorded separately against its tree ID. Scan again if the index changes. No sensitive values are persisted in the summaries. |
| CI test selection | [94 passed](evals/final_v1/ci-selection.xml) in 528.82 s with the same local Qdrant warning. This separate local rerun covers the workflow's test files after formatting. These cases overlap the 249 above. |
| Code quality | Targeted Ruff checks for unused names, undefined references, duplicate definitions and keys passed. Git whitespace checks passed. This is narrower than a complete style or type audit. |

## Failed attempts and boundaries

- The initial core images had OS and vendored installer findings. [Initial measurements](evals/final_v1/before-trim/) were retained separately. One archive wrapper compared a multi-platform image index to a config ID and failed its identity assertion. Windows output encoding also interrupted scan capture. The final evidence uses a separate UTF-8 filesystem scan that runs the scanner against each immutable candidate ID with networking disabled. Only the injected scanner and database mount paths are skipped.
- Initial offline ingestion could not resolve the tokenizer. The fixture now exposes the same cached MPNet snapshot at its expected relative name. The first Compose harness encountered Windows encoding errors. A later retry encountered a stopped Docker engine. After correcting UTF-8 capture and restarting Docker, the final isolated rehearsals passed.
- The pre-existing environment has a wider and older dependency set. Its complete pytest pass is separate from container runtime tests. Neither a fresh full Atlas replay, malicious file campaign, comprehensive load test, hosted GitHub Actions run nor AWS deployment was performed.
- The workflow validates an offline subset and builds both images. Release tags additionally check OSV and high/critical container findings. The new tag check is expected to reject these base images. No tag was created.

## Reproduction

Use a disposable checkout and review paths before running. These commands write current evidence under evals/final_v1. Keep dated results intact. Use Python 3.11, Docker with Linux containers and Compose v2. Prepare the [local model fixtures](evals/independent_20261206/REPRODUCE.md) including the 197-point reference index for the persistence drill. For the live check provide an existing approved Groq key only. It sends two fictional queries to the configured provider and consumes quota. Other checks need no provider credentials.

```powershell
New-Item -ItemType Directory -Path scratch -Force | Out-Null
$r = 'evals/final_v1'
$env:PYTHONUTF8 = '1'
$env:TRUSTRAG_RESULTS_DIR = (Resolve-Path $r).Path
python -m pip check
python evals/remediation_20261206/checks.py tests
# In a separate test shell using the environment and file list from .github/workflows/validation.yml
# append --junitxml=evals/final_v1/ci-selection.xml to the pytest step to save the subset report.
ruff check app ui evals/final_v1 scripts/prepare_private_demo.py tests/test_v1_security.py --select F401,F841,F821,F811,F601
git diff --check
docker build -t trustrag-api:v1-review .
docker build -t trustrag-ui:v1-review ui
python "$r/scan.py" api ui
docker run --rm -v trustrag-v1-trivy:/root/.cache/trivy aquasec/trivy:0.69.3 image --download-db-only --db-repository ghcr.io/aquasecurity/trivy-db:2 --timeout 15m
python "$r/rootfs_scan.py"
python "$r/compose_smoke.py"
python "$r/ui_smoke.py"
python "$r/live.py"
python evals/remediation_20261206/deployment.py
```

Scan exit success on the offline filesystem harness means that results were captured. Apply the severity decision above. The release workflow enforces its own nonzero finding exit code. A fresh OSV query, vulnerability database or rebuilt image can change results. The OSV batch endpoint receives package names and versions. To repeat the workstation and secret checks in PowerShell, keep the raw reports private.

```powershell
python -m pip list --format=freeze --disable-pip-version-check | Where-Object { $_ -match '^[A-Za-z0-9_.-]+==[A-Za-z0-9_.+-]+$' } | Set-Content -Encoding ascii scratch/v1-local-packages.txt
pip-audit --disable-pip --no-deps --progress-spinner off --vulnerability-service osv --format json --output scratch/v1-local-audit.json -r scratch/v1-local-packages.txt
$repo = (Resolve-Path .).Path
$reports = (Resolve-Path scratch).Path
docker run --rm --network none --mount "type=bind,source=$repo,target=/src,readonly" --mount "type=bind,source=$reports,target=/reports" -e GIT_CONFIG_COUNT=1 -e GIT_CONFIG_KEY_0=safe.directory -e GIT_CONFIG_VALUE_0=/src zricethezav/gitleaks:v8.28.0 git --log-opts=--all --redact=100 --no-banner --report-format json --report-path /reports/v1-history.json /src
python evals/final_v1/secret_scan.py
python evals/final_v1/triage.py
```

No AWS resource, public endpoint, Git commit, push or publication was created during this review.
