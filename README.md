# TrustRAG

A document question-answering application with hybrid search, evidence-linked answers and access controls. FastAPI serves a stateless query endpoint and a streaming chat API. Streamlit displays sources, latency and feedback. The project includes the evaluation data and failure analyses behind its design choices.

**v1.0 portfolio release candidate · MVP · 14 December 2026**

**Deployment remains on hold**, including private AWS evaluation. The original Debian release candidate failed the container gate. The replacement runtime images passed [local scans on 15 December](evals/cloudflare_20261215/checks.json). Hosted CI, deployment approval and live platform validation are still outstanding.

The [Cloudflare build and deployment guide](CLOUDFLARE_DEPLOYMENT.md) covers the Python 3.11 fix, the two-container dry run and outstanding release gates. This checkout disables Cloudflare traffic.

[Validation and release decision](FINAL_VALIDATION_REPORT.md) · [Architecture](ARCHITECTURE.md) · [Security audit](FINAL_SECURITY_AUDIT.md) · [AWS runbook](AWS_DEPLOYMENT_GUIDE.md) · [Limitations](KNOWN_LIMITATIONS.md)

## What to look at

- [Ingestion](app/ingestion/processor.py) converts supported files to chunks, writes deterministic IDs, and records hashes and embedding identity for repeat runs.
- [Retrieval](app/services/retrieval) combines dense Sentence Transformers vectors with sparse BM25 in Qdrant, then reranks candidates with FlashRank. Restricted mode filters document sources by principal.
- [Orchestration](app/agents/pipeline.py) coordinates policy checks, history, retrieval, evidence sufficiency and generation through the [LiteLLM SDK](app/gateway) and Groq. Follow-up rewriting is selective. The separate LangGraph implementation is experimental.
- [Chat](app/api/routes/chat.py) streams server-sent events. Terminal outcome, citation IDs and conversation state matter when assessing success. A successful HTTP handshake alone says little about answer quality.

## Evidence

These are **historical measurements** from the [generalization study](GENERALIZATION_AND_RELIABILITY.md) and [frozen artifacts](evals/generalization_20261213). They were collected before the maintenance changes.

| Atlas holdout | Result |
|---|---:|
| Task success | 60/64 (93.75%) |
| Answer correctness | 52/55 (94.55%) |
| Retrieval Recall@5 | 98.18% |
| Strict factual support | 79/79 |
| Citation accuracy | 69/70 (98.57%) |
| End-to-end p95 | 3.067 s |

The historical **92/100** is a weighted engineering acceptance score. Answer correctness uses the 55 eligible questions in the table. Atlas was a small fictional corpus. These figures cannot establish quality on a new customer's data or latency on AWS. The [maintenance evidence](evals/final_v1) covers regression and deployment checks. No fresh accuracy score was assigned.

## Run a private demo

Use a trusted machine with Docker Engine or Docker Desktop in Linux container mode, Compose v2 and Python 3.11. Initial builds require network access, several GB of disk and model downloads. Use an approved Groq account with available quota. Provider requests can incur usage. The first command prompts privately for the Groq key and a **different**, randomly generated reviewer key from a password manager (32+ letters, digits, underscores or hyphens). Save the reviewer key for sign-in. It creates ignored files under `deploy/private/` and refuses to overwrite that directory.

```sh
python scripts/prepare_private_demo.py
docker compose config --quiet
docker compose build
python scripts/check_release_image.py trustrag-api:v1-review
python scripts/check_release_image.py trustrag-ui:v1-review --ui
```

Check the [security requirements](FINAL_SECURITY_AUDIT.md) before running. Index the provided fictional file once with the API stopped. Run from the repository root in PowerShell or a POSIX shell.

```sh
docker compose run --rm --no-deps -v "${PWD}/deploy/private/docs:/docs:ro" api python -m app.ingestion.processor /docs demo
docker compose up -d --no-build
docker compose ps
curl -fsS http://127.0.0.1:8080/ready
```

Open [Streamlit](http://127.0.0.1:8501) and enter only the reviewer key. Ask **How long does Alder retain rejected manifests?** Check the answer against the 37 hours in `guide.txt`. Follow with **Which TCP port does the registry mirror use?** Inspect the citation for 7447. Ask for an undocumented support phone number to check abstention. This is a demo, never a benchmark.

Stop with `docker compose stop ui api` before re-indexing. Preserve the state volume. Use unique relative source paths and update exact grants before changing the corpus. A changed policy requires recreating the processes. Never point the demo at private data or share one identity between reviewers.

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
| GET /config and /graph | Runtime settings and optional experimental graph. Preview is disabled by default. |

## Development and review

For a separate source environment, create and activate a clean Python 3.11 venv, then install the CPU runtime and development dependencies. Keep the older judge notebooks isolated. Tests use fixtures. Run in a disposable checkout without a real environment file, provider keys or live databases.

```sh
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.14.1
python -m pip install -r requirements.txt
python -m pip check
python -m pytest -q tests
```

See [configuration](DOCS/05_ENVIRONMENT_VARIABLES.md) for local Python startup and [troubleshooting](DOCS/06_KNOWN_GOTCHAS.md) for common failures. [Maintenance notes](FINAL_CODE_CLEANUP_REPORT.md) distinguish active code from archived experiments. Dated reports, notebooks, and earlier design notes preserve historical behavior. Use the linked v1.0 documents for current deployment decisions.
