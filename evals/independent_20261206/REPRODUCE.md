# Reproducing the December 6 TrustRAG evaluation

Use commit `c11aebaa37467342fffd93bfb7cc4b46f7fcccbd` and Python 3.11 from the repository root. The audit directory is separate from that commit. Preserve its results before rerunning. The scripts overwrite their own result files. The fixed inputs and acceptance criteria are in `fixture.json` and `protocol.md`. Each product harness allocates a fresh scratch directory. These are PowerShell commands.

## Saved-evidence verification

```powershell
$py = (Resolve-Path .venv/Scripts/python.exe).Path
$a = 'evals/independent_20261206'
& $py "$a/summarize.py"
& $py "$a/grade.py"
& $py "$a/inspect_inputs.py"
```

The first two commands need only Python's standard library and the saved JSON. Inspection also needs Git, the image inventory and the JUnit XML. Grading rebuilds the evaluator's annotations of these particular recorded responses. New provider answers require a fresh claim review before scoring. Keep the original audit folder available for comparison.

## Local API and retrieval measurements

Use the repository's Python environment with the production dependencies, pytest, httpx, psutil, Streamlit and ingestion extras from requirements.txt. The following paths refer to the original workstation. On another host, provision the identical model snapshots and seed index first. Compare the 34 local model-file hashes, Python version and key host package versions against [the workstation manifest](host-models.json). The archive contains query-level outputs but does not redistribute the weights or the source Qdrant snapshot.

- `scratch/readiness-ir/container-model` contains the local 768-dimensional all-mpnet-base-v2 SentenceTransformer. The Hugging Face tokenizer cache must also resolve `sentence-transformers/all-mpnet-base-v2` offline.
- `scratch/readiness-ir/bm25/models--Qdrant--bm25/snapshots/22b8d2af71a76161e18dd432d2cee0eefa66e412` contains the BM25 files. Keep only the intended snapshot in that snapshots directory.
- `scratch/readiness-ir/ranker-cache/ms-marco-TinyBERT-L-2-v2` contains FlashRank's cross-encoder. `scratch/readiness-ir/index` is the 197-point reference snapshot. Noise testing also needs the matching repository processed noisy JSON. The 16-document fixture builds its own in-memory collection.
- The application imports provider clients during initialization. Configure the existing local environment, with placeholders for offline runs. Live runs need the previously configured providers and account. No secrets are required to review saved measurements.

```powershell
$env:LANGSMITH_TRACING = 'false'
$env:LOGFIRE_SEND_TO_LOGFIRE = 'false'
$env:HF_HUB_OFFLINE = '1'
$env:EMBEDDING_BACKEND = 'local'
$env:QDRANT_CLUSTER_ENDPOINT = ':memory:'
$env:DENSE_EMBEDDING_MODEL = (Resolve-Path scratch/readiness-ir/container-model).Path
$env:FLASHRANK_CACHE_DIR = (Resolve-Path scratch/readiness-ir/ranker-cache).Path
$env:BM25_MODEL_PATH = (Get-ChildItem scratch/readiness-ir/bm25/models--Qdrant--bm25/snapshots -Directory | Select-Object -First 1).FullName
$runState = New-Item -ItemType Directory -Path ('scratch/qa-' + [guid]::NewGuid())
$env:SQLITE_DB_PATH = Join-Path $runState.FullName 'checkpoints.db'
$env:FEEDBACK_DB_PATH = Join-Path $runState.FullName 'threads.db'
& $py -m pytest -q tests "--junitxml=$a/test-results.xml" "--basetemp=$($runState.FullName)/pytest"
& $py "$a/run.py" offline
& $py "$a/extended.py" load
& $py "$a/noise.py"
& $py "$a/seed_diagnosis.py"
& $py "$a/ui_smoke.py"
```

For a paired rerank replay, copy the reference index while quiescent to an unused directory. Each query supplies the same candidate list to the two arms. Reuse the model settings above.

```powershell
$indexCopy = Join-Path $runState.FullName 'replay-index'
Copy-Item -LiteralPath scratch/readiness-ir/index -Destination $indexCopy -Recurse
$env:QDRANT_CLUSTER_ENDPOINT = $indexCopy
$env:QDRANT_COLLECTION = 'enterprise_rag_v2'
$env:HYBRID_SEARCH = 'true'
$env:RERANKER_MIN_SCORE = '0.08'
$env:RERANKER_RELATIVE_MARGIN = '0.20'
& $py -m evals.scripts.compare_rerank_inputs --split dev --output "$a/replay-dev.json"
& $py -m evals.scripts.compare_rerank_inputs --split test --output "$a/replay-test.json"
```

## Provider and dependency checks

The live commands send fictional fixture content or ordinary topic-control questions through the project's configured Groq and Portkey integrations. Latency, model decisions, availability, token usage and advisory databases can change between runs. Review newly generated answers directly against the frozen sources.

```powershell
& $py "$a/run.py" live
& $py "$a/stream_sample.py"
& $py "$a/extended.py" policy
& $py "$a/advisories.py"
```

## Container smoke

The original run used a Linux API image, a read-only copy of the model/index fixtures and disabled outbound networking. `image-inventory.json` preserves installed Python versions and normalized SHA-256 hashes for application modules. `container-smoke.txt` preserves the observed HTTP statuses. To repeat on a Docker host, build from the target commit and run the saved checker. An image rebuilt against newer package repositories can differ. This command tests the rebuilt image, and its package inventory must be compared separately.

```powershell
docker build -t trustrag-audit .
$inventory = (Resolve-Path "$a/capture_image.py").Path
docker run --rm --network none --mount "type=bind,source=$inventory,target=/tmp/inventory.py,readonly" trustrag-audit python /tmp/inventory.py | Set-Content -Encoding utf8 "$a/rebuilt-image-inventory.json"
$modelRoot = (Resolve-Path scratch/readiness-ir).Path
$checker = (Resolve-Path "$a/container_check.py").Path
docker run --rm --network none --mount "type=bind,source=$modelRoot,target=/fixture,readonly" --mount "type=bind,source=$checker,target=/tmp/check.py,readonly" -e AUTH_MODE=apikey -e API_KEYS=local-audit-key -e GROQ_API_KEY=local-placeholder -e PORTKEY_API_KEY=local-placeholder -e QDRANT_CLUSTER_ENDPOINT=/tmp/test-index -e QDRANT_COLLECTION=enterprise_rag_v2 -e EMBEDDING_BACKEND=local -e DENSE_EMBEDDING_MODEL=/fixture/container-model -e SQLITE_DB_PATH=/tmp/graph.db -e FEEDBACK_DB_PATH=/tmp/threads.db -e HF_HUB_OFFLINE=1 -e LOGFIRE_SEND_TO_LOGFIRE=false -e LANGSMITH_TRACING=false trustrag-audit python /tmp/check.py
```

The Streamlit harness renders the real app and supplies a recorded SSE answer through a mocked HTTP transport. Inspect `ui-smoke.json` for the two roles, exception lists, POST count and answer preservation. This measures rendering and client handling. Browser accessibility, network streaming, and production identity integration require separate tests.
