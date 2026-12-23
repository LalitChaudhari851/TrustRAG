# TrustRAG v1.1 | Final local validation

23 December 2026 · **Portfolio MVP · RELEASE_STATUS=hold**

The workspace demonstrates an integrated RAG application on a local development machine. Automated regression and local startup checks passed. Security gates failed. Keep the application offline for review. Publication, private AWS, Cloudflare and public deployment have no approval. No changes were committed or pushed, no tags were created and hosted Actions did not run.

## Regression evidence

| Local check | Result |
|---|---|
| Python 3.11 pytest, complete tests directory | 264 passed, 1 local Qdrant payload-index warning. Initial restricted Windows run had 262 passes and 2 file replacement errors. The unchanged suite passed with normal temporary storage. |
| Container startup restrictions and Worker routing | 3 Python unittest and 7 Node tests passed |
| Frontend Vitest | 74 passed across 10 files |
| Playwright Chrome | 63 passed across desktop, tablet and mobile |
| Chrome with FastAPI and isolated storage | 1 passed, with provider doubles |
| Static and build checks | ESLint, Prettier, TypeScript, Vite build, generated API types, FastAPI schema, historical archive consistency and pip check passed |
| Docker | API, Streamlit and React/nginx images built. Compose config and nginx syntax passed. All three services became healthy. |

**412 passing tests.** The count excludes manual checks, build steps and security scans. No live Groq test was authorized. No benchmark was rerun. The [historical metrics](README.md#evidence) carry their original denominators and limitations.

Coverage included invalid and expired credentials, protected routes, cancellation and missing terminal events, citations and focus return, conversation switching, persistence, feedback, document validation, duplicate detection, failed ingestion, deletion and isolation. The dashboard and drawer tests checked historical data, unavailable diagnostics, responsive layouts and error states. Browser fixtures simulate provider output. The separate FastAPI test exercised real HTTP handlers and disposable storage.

### Container checks

An isolated Compose project used temporary keys, a fictional guide, a disposable volume, an internal network and cached embedding and BM25 weights. It substituted local image names and disabled restarts. Checks ran inside the shared network namespace. Cold downloads, external provider reachability and remote ingress were outside this test.

- Ingestion finished with exit 0. The Qdrant client destructor logged an ignored Python shutdown ImportError. The API subsequently opened the index and passed readiness. This warning remains open.
- The nginx proxy served a deep SPA link and the historical snapshot. Anonymous config returned 401, authorized config and threads returned 200 and the excluded graph path returned 404. Streamlit health returned 200.
- A temporary upload grant enabled a fictional TXT upload through nginx. Creation returned 201 with ready status and chunks. Status returned 200, deletion 204 and subsequent access 404. The temporary project and state were removed.
- With the existing FastAPI fixture in a separate network-isolated run, nginx delivered two status events, two tokens 2.002 seconds apart and a final done event. The fixture deliberately delays the second token. This checks buffering, not model speed.

## Security review and decisions

The auth client keeps keys in memory, omits cookies, rejects redirects and clears query state at the auth boundary. The Markdown renderer skips raw HTML and restricts links. The browser proxy limits paths and forwarded headers, drops trace overrides, disables caching and buffering, and adds CSP. The static evaluation snapshot is public by design. Keep private data out of browser assets. The same-origin proxy does not replace server authorization.

Reviewed server paths enforce identity on managed files, restrict searchable uploads to ready grants, exclude managed records from unscoped search and recheck selected sources. Guard exceptions and malformed results fail closed. Tests cover principal separation and sign-out. These checks do not prove isolation for a multi-worker system. Browser cancellation cannot guarantee cancellation of upstream work. Deleting a document does not erase prior answers or backup copies.

The local npm audits reported zero known vulnerabilities for both lockfiles. Docker flagged the variable name AUTH_MODE in the Python Dockerfiles. Its value selects API-key mode and contains no key. A passing package consistency check cannot clear an advisory.

| Image | OSV Python inventory | Trivy HIGH / CRITICAL |
|---|---|---|
| React/nginx | No Python runtime | 0 / 0. Trivy warned its EOL list lacked Alpine 3.24. |
| Streamlit | 1 finding in 37 distributions | 2 / 0 |
| API | 3 findings in 206 distributions | 4 / 0 |

OSV flagged Pillow 13.0.0 (GHSA-rr9w-vmjp-9cg9) in both Python images, plus pypdf 6.21.4 (GHSA-vxwm-8m4v-3m2w) and Transformers 5.24.1 (GHSA-p9cj-vqc4-6qf6) in the API.

Trivy found expat CVE-2026-141596 and shadow-utils CVE-2026-150246 in both Amazon Linux images. API findings also included pypdf CVE-2026-150312 and Transformers CVE-2026-145808. The Python image scans completed using local image streams and independent memory caches after a stalled mount and cache contention. All three scans used the workflow scanner digest and the refreshed local database. The totals overlap across tools and images. These are scanner matches. No exploitation or reachability testing was performed. Keep uploads disabled. No exceptions, downgrades or changes to thresholds were applied.

**Secret review.** Redacted Gitleaks directory scan of Git-tracked and nonignored candidate files plus the built browser assets returned 60 generic API-key alerts (exit 1). Of these, 59 match the [earlier snapshot](evals/final_v1/secrets.json) by path and count. Its [triage](evals/final_v1/triage.json) identifies file hashes, UUID rows and fixtures. The additional alert in `evals/cloudflare_20261215/checks.json` line 249 matches the SHA-256 of `cloudflare/api_start.py`. No confirmed credential and no frontend matches. No findings were suppressed. This is a working-copy check. No staged release or history was scanned in Phase 6.

Local image IDs (SHA-256) identify these builds only.

```text
api fe432be1742552925cb678ae2b4e695985661bfc71b2c1e763accad5fd8c259a
ui  9f3ee0e41f1732cb6f59788353f52bfac0bce5e0be775b0c749b2ab4efc2aa12
web c5abdd1833dbd3955b788efbce51def82570d7a009a74a075145d2a38cfc5e0a
```

## Reproduction and maintenance

Use a clean local checkout with temporary storage, offline fixtures, Chrome and the [README prerequisites](README.md#development-and-review). Run the backend tests with provider credentials removed. Use the documented [frontend checks](frontend/README.md) and [CI commands](.github/workflows/validation.yml). Also run the following from the repository root with the Python environment active and PLAYWRIGHT_CHANNEL set to chrome.

```sh
python -m pytest -q tests
python -m unittest cloudflare.test_start
python frontend/scripts/export_openapi.py --check
npm test
npm audit --audit-level=low
cd frontend
npm audit --audit-level=low
npm run api:check
node scripts/evaluations.mjs --check
npx playwright test -c backend.config.ts
```

The workflow adds frontend checks, browser fixtures and a web image gate. Existing Python and Worker gates remain in place. Maintain this as a single-worker portfolio project. Allow necessary security patches, critical fixes and explicitly approved deployment work only. Rebuild and rescan all changed images, repeat the staged secret review, require green hosted validation and obtain explicit approval before changing the hold. Cloud recovery, scale and live provider behavior remain unverified.

## Exact Phase 6 project files

- `.github/workflows/validation.yml`
- `compose.yaml`
- `frontend/.dockerignore`
- `frontend/Dockerfile`
- `frontend/nginx.conf`
- `README.md`
- `AWS_DEPLOYMENT_GUIDE.md`
- `DOCS/screenshots/evaluations.png`
- `DOCS/screenshots/mobile-evidence.png`
- `FINAL_VALIDATION_V1_1.md`

Earlier uncommitted application, test and design changes remain in the workspace. This list excludes ignored local test outputs and temporary validation helpers under scratch. No Phase 6 changes to application logic, prompts, ranking, models or Cloudflare release settings.
