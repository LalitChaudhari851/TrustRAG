"""Scan Git-visible files. Keep redacted reports in ignored scratch, never print matches."""

import collections
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

out = Path(__file__).resolve().parent
root = out.parents[1]
snapshot = Path(tempfile.mkdtemp(dir=root / "scratch", prefix="v1-export-"))
paths = (
    subprocess.check_output(
        ["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=root
    )
    .decode()
    .strip("\x00")
    .split("\x00")
)
for rel in paths:
    p = root / rel
    if p.is_file() and not p.is_symlink():
        target = snapshot / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, target)
report = root / "scratch/v1-export.json"
run = subprocess.run(
    [
        "docker",
        "run",
        "--rm",
        "--network",
        "none",
        "--mount",
        f"type=bind,source={snapshot},target=/src,readonly",
        "--mount",
        f"type=bind,source={report.parent},target=/reports",
        "zricethezav/gitleaks:v8.28.0",
        "dir",
        "--redact=100",
        "--no-banner",
        "--report-format",
        "json",
        "--report-path",
        "/reports/" + report.name,
        "/src",
    ]
)
assert run.returncode in [0, 1]
result = {"snapshot_files": len(paths)}
for name, path in [
    ("snapshot", report),
    ("history", report.parent / "v1-history.json"),
]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    result[name] = dict(
        alerts=len(data),
        rules=dict(collections.Counter(x["RuleID"] for x in data)),
        paths=dict(collections.Counter(x["File"] for x in data)),
        commits=len({x["Commit"] for x in data if x["Commit"]}),
    )
(out / "secrets.json").write_text(json.dumps(result, indent=2))
print("snapshot", result["snapshot"]["alerts"], "history", result["history"]["alerts"])
raise SystemExit(run.returncode)
