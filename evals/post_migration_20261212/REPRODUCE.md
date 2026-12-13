# Reproducing the December 12–13 audit

The source snapshot includes pre-existing uncommitted changes. Match [normalized SHA-256 hashes](input-hashes.json) and the [image inventory](image-inventory.json). Run in a disposable copy of the repository with the Python 3.11 project environment, existing local models, and `scratch/readiness-ir` prepared as in the [original audit](../independent_20261206/REPRODUCE.md). The archived seed snapshot must contain 197 points. Model caches, provider credentials and indexed data are local prerequisites. Run the following from the repository root. The harness writes results to the evaluation directory in that copy. Keep the captured evidence separate.

```powershell
$env:TRUSTRAG_RESULTS_DIR = (Resolve-Path evals/post_migration_20261212).Path
.\.venv\Scripts\python evals/remediation_20261206/checks.py tests
.\.venv\Scripts\python evals/post_migration_20261212/measure.py alder live
.\.venv\Scripts\python evals/post_migration_20261212/measure.py peregrine live
.\.venv\Scripts\python evals/post_migration_20261212/measure.py policy policy
.\.venv\Scripts\python evals/post_migration_20261212/measure.py nacre live
.\.venv\Scripts\python evals/post_migration_20261212/measure.py alder offline
.\.venv\Scripts\python evals/post_migration_20261212/measure.py peregrine offline
.\.venv\Scripts\python evals/post_migration_20261212/measure.py nacre offline
.\.venv\Scripts\python evals/post_migration_20261212/seed.py
.\.venv\Scripts\python evals/post_migration_20261212/labels.py
docker desktop start
.\.venv\Scripts\python evals/remediation_20261206/deployment.py
.\.venv\Scripts\python evals/remediation_20261206/scan_image.py
.\.venv\Scripts\python evals/post_migration_20261212/analyze.py
.\.venv\Scripts\python evals/post_migration_20261212/score.py
```

Live generation and policy probes use the configured Groq account. Synthetic labels are stored in fixture files and excluded from the requests. The policy probe substitutes empty downstream retrieval to isolate guard decisions. In offline runs guard and generation are doubled. The archived offline runner issues separate RRF control checks after the standard TinyBERT measurements. No live calls use those diagnostic overrides. The application startup can still contact the Groq model catalog. The isolated image drill uses a disposable PostgreSQL 16 container with temporary storage.

The original Streamlit smoke test uses the archived first SSE fixture. Redirect its result path when replaying it from PowerShell.

```powershell
@'
from pathlib import Path
p = Path("evals/independent_20261206/ui_smoke.py").resolve()
source = p.read_text(encoding="utf8").replace('(here/"ui-smoke.json")', '(here.parent/"post_migration_20261212/ui-smoke.json")')
exec(compile(source, str(p), "exec"), {"__file__": str(p)})
'@ | .\.venv\Scripts\python -
```

For the advisory check, retrieve the four OSV URLs recorded in [advisories.json](advisories.json) and compare their ranges with the installed version in [image-inventory.json](image-inventory.json). The image scanner submits package names and versions to OSV. Neither account credentials nor the corpus are part of that lookup.

```powershell
$advisoryData = Get-Content -Raw evals/post_migration_20261212/advisories.json | ConvertFrom-Json
$advisoryData.advisories | ForEach-Object { Invoke-RestMethod -Uri $_.source | Select-Object id,summary,modified,severity,affected }
(Invoke-RestMethod -Uri 'https://pypi.org/pypi/orjson/json').info.version
```

## Evidence interpretation

The primary, stream, and holdout responses were collected on December 12. Remaining offline replications and Docker validation finished December 13 IST. The original sandboxed offline invocation stopped on a Windows manifest-replacement permission error before producing a benchmark. Rerunning with scratch rename permissions used new state. The Docker engine was initially unavailable and the first startup timed out. The later drill completed. The Linux ranking script printed a Qdrant shutdown warning after producing all rows. The label inspection required UTF-8 console output. Check the full record count on any rerun.

The manual verdicts and source annotations in analyze.py describe these archived answers. Review each new response before reusing those verdicts. The grade script checks measurements and combines them with the documented reviewer decisions. It intentionally asserts this audit's evidence. A changed output requires re-adjudicating the affected rows. Streaming times are observed at ASGI send. Wall times, ordering and model responses can vary. Offline runs overlapped other local work. Production labels require independent human review.
