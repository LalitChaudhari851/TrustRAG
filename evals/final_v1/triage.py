"""Classify Gitleaks alerts by source shape without printing any matching text."""

import json
import re
import subprocess
from collections import Counter
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parents[1]
summary = {}
cache = {}
for scan in ("history", "export"):
    alerts = json.loads((root / f"scratch/v1-{scan}.json").read_bytes())
    counts = Counter()
    for alert in alerts:
        name = alert["File"].removeprefix("/src/")
        commit = alert.get("Commit")
        key = commit, name
        if key not in cache:
            data = (
                subprocess.check_output(["git", "show", f"{commit}:{name}"], cwd=root)
                if commit
                else (root / name).read_bytes()
            )
            cache[key] = data.decode("utf-8-sig", errors="replace").splitlines()
        line = cache[key][alert["StartLine"] - 1]
        kind = "review"
        if name.endswith(".json") and re.search(
            r'"[^"]+\.(?:py|json|txt|safetensors|bin|onnx|model|yaml|vocab|md)"\s*:\s*"[a-fA-F0-9]{64}"',
            line,
        ):
            kind = "file hashes"
        elif name.endswith("results.csv") and re.search(
            r"[a-f\d]{8}(?:-[a-f\d]{4}){3}-[a-f\d]{12}", line
        ):
            kind = "evaluation row with UUIDs"
        elif name == "tests/test_batch_eval.py" and (
            "Portkey proxy error" in line or "Header" in line
        ):
            kind = "redaction fixture"
        elif (
            name == "notebooks/01_guardrails.ipynb" and "My API token is token:" in line
        ):
            kind = "guard input fixture"
        if kind == "review":
            print(name, alert["StartLine"])
        counts[kind] += 1
    summary[scan] = dict(counts)
print(summary)
(here / "triage.json").write_text(json.dumps(summary, indent=2))
