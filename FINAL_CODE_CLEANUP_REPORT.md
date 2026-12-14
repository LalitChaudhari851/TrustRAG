# TrustRAG v1.0 | Maintenance review

14 December 2026 · Local changes relative to `d2b63bb` · [Validation](FINAL_VALIDATION_REPORT.md) · [Audit](FINAL_SECURITY_AUDIT.md)

The release candidate keeps the existing document pipeline and Groq integration. No ranking experiment, prompt retuning or score adjustment was performed.

## Changes by area

| Files | Verified issue and disposition |
|---|---|
| [app/main.py](app/main.py), [config](app/config.py), [API schemas](app/models/api_schemas.py), [errors](app/api/errors.py) | Removed validation input echoes, bounded feedback IDs, made wildcard CORS invalid, added response cache and content-type controls. Made external graph rendering opt-in, bounded and closed the model catalog client and ensured checkpoint cleanup after startup failure. Readiness now checks hybrid compatibility and a real chat-store read. |
| [Chat](app/api/routes/chat.py), [threads](app/api/routes/threads.py) | Correlate SSE and HTTP request IDs, retain no-store responses and remove unused imports. Preserve ownership checks and incomplete-turn handling. |
| [Ingestion](app/ingestion/processor.py), loaders for [text](app/ingestion/loaders/text.py), [PDF](app/ingestion/loaders/pdf.py) and [Office](app/ingestion/loaders/office.py) | Configurable processed output, bounded transient lock retries, temp-file flush and sync before replacement, actionable partial-write errors and explicit failure on an unreadable manifest. Removed redundant writes and unnecessary exception details. |
| [Persistence](app/agents/persistence.py), [embedding](app/services/retrieval/embedding.py), [ranking](app/services/retrieval/ranking_service.py) | Replaced raw exception logging in reviewed paths with error classes. Preserve fail-closed backend selection and ranker behavior. |
| [Graph](app/agents/graph.py), [responder](app/agents/nodes/responder.py), [guardrails](app/guardrails), [gateway exports](app/gateway/__init__.py) | Removed unused bindings and imports in graph nodes, orchestrator, rails and single-call guard. Made intended package exports explicit. |
| [Streamlit](ui/app.py), [compatibility launcher](ui/st_cloud_ui.py) | Consolidated two frontends. Removed the legacy question logger and unused tracing UI. Require HTTPS off loopback and reject redirects. Validate SSE payloads and terminal completion, distinguish rate limits, close responses and update deprecated button sizing. |
| [API dependencies](requirements-prod.txt), [UI dependencies](ui/requirements.txt), [development dependencies](requirements.txt) | Separated profiles. Removed duplicate Gemini declarations and obsolete Portkey guidance. Kept the optional NeMo stack and its import dependencies. See the audit for exact security changes. |
| [Dockerfile](Dockerfile), [UI Dockerfile](ui/Dockerfile), [UI context](ui/.dockerignore), [Compose](compose.yaml) | Added a dedicated non-root UI build, persistent state, bounded shutdown, local-only port bindings and isolated credentials. Removed installer packages from both runtime filesystems and build compilers from the API. |
| [Workflow](.github/workflows/validation.yml), [release check](scripts/check_release_image.py), [demo helper](scripts/prepare_private_demo.py), [.gitignore](.gitignore), [template](.env.example) | Extended CI coverage and dependency gates to the UI, kept the existing orjson and OSV checks, and added an interactive, non-overwriting fixture setup. Excluded private deployment files, keys and local state. |
| [Tests](tests/test_v1_security.py), [review artifacts](evals/final_v1) | Added eight targeted tests and independent container, UI, scan and live checks. Original tests and dated benchmark artifacts remain intact. |
| [README](README.md), [architecture](ARCHITECTURE.md), [settings](DOCS/05_ENVIRONMENT_VARIABLES.md), [troubleshooting](DOCS/06_KNOWN_GOTCHAS.md) | Replaced stale setup and serving descriptions. Added the release reports, limitations and [AWS guide](AWS_DEPLOYMENT_GUIDE.md). The reproducible demo replaces the need for an unverified screenshot. |

## Retained intentionally

- The live API calls [execute_rag_pipeline](app/agents/pipeline.py). The separate LangGraph graph still supports optional rendering, checkpoint initialization and historical experiments. Removing it would require changes to startup, configuration, dependencies and reproducibility. It is documented as experimental. Graph behavior cannot establish the behavior of the HTTP endpoints.
- The [gateway](app/gateway) uses LiteLLM in process. Historical migration reports, old evaluator parsers, redaction tests and notebooks may refer to Portkey. Those references do not require a Portkey service or SDK for serving.
- Archived scripts, original corpora, results, notebooks and design notes remain available. Legacy judge tools such as Ragas require a separate historical environment. Recover its old dependency list with `git show d2b63bb:requirements.txt` if required for an isolated reproduction. That list is unpinned in places and unsuitable for deployment.
- No tracked historical file was deleted. Ignored workspaces, model caches, local databases and credentials were left in place. Do not distribute the entire working directory.

## Review before commit

Review the actual paths with `git status --short`, `git diff --stat`, `git diff --check` and `git ls-files --others --exclude-standard`. Inspect untracked reports and scripts as well as tracked changes. Stage only reviewed files, then inspect the staged diff and repeat secret scans. Preserve the distinction between code publication and service exposure. The local changes are uncommitted. No tag, push or release was made.
