# TrustRAG

**v1.1 · Portfolio MVP · Deployment on hold**

TrustRAG answers questions over authorized documents. The React and TypeScript workspace supports streaming chat, numbered citations, searchable history, feedback, optional document management and a read-only evaluation dashboard. Streamlit remains available as a separate client.

**Release decision** — [v1.1 validation and open security findings](FINAL_VALIDATION_V1_1.md). The latest dependency scan failed. The [15 December scan](evals/cloudflare_20261215/checks.json) applies only to earlier images. Keep `RELEASE_STATUS=hold` for private AWS and public use.

The [Cloudflare build and deployment guide](CLOUDFLARE_DEPLOYMENT.md) covers the Python 3.11 fix, the two-container dry run and outstanding release gates. This checkout disables Cloudflare traffic.

[Frontend guide](frontend/README.md) · [Backend architecture](ARCHITECTURE.md) · [v1.0 security audit](FINAL_SECURITY_AUDIT.md) · [AWS runbook](AWS_DEPLOYMENT_GUIDE.md) · [Limitations](KNOWN_LIMITATIONS.md)

## Workspace

Actual Chrome captures from the local browser suite. The desktop dashboard reads archived results. The mobile evidence drawer uses fictional test passages and fixture timings.

![Desktop historical evaluation dashboard](DOCS/screenshots/evaluations.png)

<img src="DOCS/screenshots/mobile-evidence.png" width="310" alt="Mobile evidence drawer with cited passage and available retrieval details">

## Local architecture

```mermaid
flowchart TD
    B[React · Vite · Tailwind · TanStack Query] -->|localhost 3000| N[nginx]
    N -->|/api prefix removed · unbuffered SSE| A[FastAPI · single worker]
    N --> E[Static historical JSON · Recharts]
    S[Streamlit · localhost 8501] --> A
    A --> P[API key · subject and document policy]
    P --> C[Chat orchestration · input guard]
    P -->|authorized uploads| I[Validation and ingestion]
    P --> D[(SQLite history, feedback and document state)]
    I --> D
    I --> Q[(Local Qdrant · dense and sparse vectors)]
    C -->|scoped search| Q
    Q --> R[FlashRank · evidence selection]
    R --> G[Grounded answer · LiteLLM SDK]
    G --> H[Groq]
    C -->|single-call guard| H
```

The API also binds to host loopback on 8080. The clients share its container network namespace. The Compose profile uses persistent local state and one writer. A model provider can receive queries and authorized passages. Use only approved data.

## What to look at

- [Ingestion](app/ingestion/processor.py) converts supported files to chunks, writes deterministic IDs, and records hashes and embedding identity for repeat runs.
- [Retrieval](app/services/retrieval) combines dense Sentence Transformers vectors with sparse BM25 in Qdrant, then reranks candidates with FlashRank. Restricted mode filters document sources by principal.
- [Orchestration](app/agents/pipeline.py) coordinates policy checks, history, retrieval, evidence sufficiency and generation through the [LiteLLM SDK](app/gateway) and Groq. Follow-up rewriting is selective. The separate LangGraph implementation is experimental.
- [Chat](app/api/routes/chat.py) streams server-sent events. Terminal outcome, citation IDs and conversation state matter when assessing success. A successful HTTP handshake alone says little about answer quality.

## Evidence

These **historical measurements** were reported on 14 December 2026 in the [generalization study](GENERALIZATION_AND_RELIABILITY.md). The [frozen artifacts](evals/generalization_20261213) predate v1.1. The dashboard compares two runs on Atlas (64 tasks) and Lab (30 tasks). Denominators vary by metric.

| Atlas holdout | Result |
|---|---:|
| Task success | 60/64 (93.75%) |
| Answer correctness | 52/55 (94.55%) |
| Answer relevance | 52/55 (94.55%) |
| Retrieval Recall@5 | 98.18% |
| Strict factual support | 79/79 |
| Citation accuracy | 69/70 (98.57%) |
| End-to-end p95 | 3.067 s |

The historical **92/100** is a weighted engineering acceptance score. Answer correctness uses the 55 eligible questions in the table. Atlas was a small fictional corpus. These figures cannot establish quality on a new customer's data or latency on AWS. The [maintenance evidence](evals/final_v1) covers regression and deployment checks. No fresh accuracy score was assigned.

## Local setup

For offline frontend review use Node 22.19+ on the 22.x line, npm and Chrome. Run from the repository root. The browser tests use fixtures. Vite binds to loopback and proxies the supported API paths to port 8080 for interactive use.

```sh
cd frontend
npm ci --ignore-scripts
npm run lint
npm run format:check
npm test
npm run build
npm run test:e2e
npm run dev
```

Set `PLAYWRIGHT_CHANNEL=chrome` in your shell before the browser tests or install Playwright Chromium. See the [frontend guide](frontend/README.md) for the isolated FastAPI test and schema verification.

### Integrated demo after security clearance

Use a trusted machine with Docker Engine or Docker Desktop in Linux container mode, Compose v2 and Python 3.11. Initial builds require network access, several GB of disk and model downloads. Use an approved Groq account with available quota. Provider requests can incur usage. The first command prompts privately for the Groq key and a **different**, randomly generated reviewer key from a password manager (32+ letters, digits, underscores or hyphens). Save the reviewer key for sign-in. It creates ignored files under `deploy/private/` and refuses to overwrite that directory.

```sh
python scripts/prepare_private_demo.py
docker compose config --quiet
docker compose build
python scripts/check_release_image.py trustrag-api:v1-review
python scripts/check_release_image.py trustrag-ui:v1-review --ui
```

Stop on any failure. Require clean OSV checks and the [workflow's Trivy gates](.github/workflows/validation.yml) on all applicable images, including nginx. After approval, index the fictional file once with the API stopped. Run from the repository root in PowerShell or a POSIX shell.

```sh
docker compose run --rm --no-deps -v "${PWD}/deploy/private/docs:/docs:ro" api python -m app.ingestion.processor /docs demo
docker compose up -d --no-build --pull never --wait --wait-timeout 600
docker compose ps
curl -fsS http://127.0.0.1:8080/ready
curl -fsS http://127.0.0.1:3000/api/ready
```

Open [React](http://127.0.0.1:3000) or [Streamlit](http://127.0.0.1:8501) and enter only the reviewer key. Ask **How long does Alder retain rejected manifests?** Check the answer against the 37 hours in `guide.txt`. Follow with **Which TCP port does the registry mirror use?** Inspect the citation for 7447. Ask for an undocumented support phone number to check abstention.

Stop with `docker compose stop web ui api` before re-indexing. Preserve the state volume. Use unique relative source paths and update exact grants before changing the corpus. A changed policy requires recreating the processes. Never point the demo at private data or share one identity between reviewers.

## API

[Local OpenAPI](http://127.0.0.1:8080/docs) describes request schemas. Use an HTTP client that keeps the key out of shell history and logs.

```python
from getpass import getpass
import requests

base = "http://127.0.0.1:8080"
headers = {"X-API-Key": getpass("Reviewer key: ")}
r = requests.post(base + "/query", headers=headers,
                  json={"q": "Which TCP port does the Alder registry mirror use?"},
                  timeout=90, allow_redirects=False)
r.raise_for_status()
print(r.json()["answer"])
```

| Route | Contract |
|---|---|
| GET / and /ready | Process liveness and index/chat readiness respectively. Readiness can return 503. |
| POST /query | Stateless JSON question in `q`. Inspect outcome and evidence. |
| POST /v1/chat/stream | JSON `q`, optional `thread_id`. Read SSE status, sources, token and terminal done/error. Treat a missing terminal event as failure. |
| GET /v1/threads and GET or DELETE /v1/threads/{thread_id} | Owner-scoped history. |
| POST /v1/feedback | Feedback associated with a message. |
| GET or POST /v1/documents | List own managed files or upload a single raw PDF, DOCX or UTF-8 TXT body. Supply the matching media type, fixed Content-Length up to 4 MiB and URL-encoded X-File-Name. |
| GET or DELETE /v1/documents/{id} | Owner-scoped status or deletion. Only ready rows grant retrieval access. |
| GET /config and /graph | Runtime settings and optional experimental graph. Preview is disabled by default. |

Uploads default to disabled. Only an operator can grant `upload_subjects` in the [restricted policy](frontend/README.md). Keep uploads disabled while image advisories remain open. React keeps the reviewer key in memory and clears private client state on sign-out. The nginx proxy allows the browser contract only, strips cookies and diagnostic headers, and disables SSE buffering and caching. Static assets including the sanitized historical snapshot are readable without a key. Never add private traces to them.

## Development and review

For a separate source environment, create and activate a clean Python 3.11 venv, then install the CPU runtime and development dependencies. Keep the older judge notebooks isolated. Tests use fixtures. Run in a disposable checkout without a real environment file, provider keys or live databases.

```sh
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.14.1
python -m pip install -r requirements.txt
python -m pip check
python -m pytest -q tests
```

See [configuration](DOCS/05_ENVIRONMENT_VARIABLES.md) for local Python startup and [troubleshooting](DOCS/06_KNOWN_GOTCHAS.md) for common failures. [Maintenance notes](FINAL_CODE_CLEANUP_REPORT.md) distinguish active code from archived experiments. Dated reports and notebooks preserve historical behavior. Follow the [v1.1 hold](FINAL_VALIDATION_V1_1.md).
