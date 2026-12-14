"""Only the current local API image and the existing Groq key, never an env-file mount."""

import json
import os
import subprocess
import sys
from pathlib import Path

from dotenv import dotenv_values

out = Path(__file__).resolve().parent
root = out.parents[1]
token = os.environ.get("GROQ_API_KEY") or dotenv_values(root / ".env").get(
    "GROQ_API_KEY"
)
if not token:
    raise RuntimeError("Groq access not configured")
tag = "trustrag-api:v1-review"
digest = subprocess.check_output(
    ["docker", "image", "inspect", "--format={{.Id}}", tag], text=True
).strip()
args = [
    "docker",
    "run",
    "--rm",
    "--cap-drop=ALL",
    "--security-opt=no-new-privileges",
    "--mount",
    f"type=bind,source={out / 'image_smoke.py'},target=/tmp/smoke.py,readonly",
    "--mount",
    f"type=bind,source={root / 'scratch/readiness-ir'},target=/fixture,readonly",
    "-e",
    "GROQ_API_KEY",
    digest,
    "python",
    "/tmp/smoke.py",
]
p = subprocess.run(
    args,
    env={**os.environ, "GROQ_API_KEY": token},
    text=True,
    encoding="utf8",
    errors="replace",
    capture_output=True,
    timeout=460,
)
rows = [json.loads(s[10:]) for s in p.stdout.splitlines() if s.startswith("V1_RESULT=")]
if not rows:
    import re

    frames = re.findall(r'File "([^"]+)", line (\d+), in (\w+)', p.stderr)
    print([frame for frame in frames if frame[0].startswith(("/app/", "/tmp/"))])
    print((p.stderr.replace(token, "[redacted]"))[-680:])
    sys.exit(1)
result = {"image": digest, "exit_code": p.returncode, **rows[-1]}
print(result)
(out / "live.json").write_text(json.dumps(result, indent=2))
sys.exit(p.returncode)
