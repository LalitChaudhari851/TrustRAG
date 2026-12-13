"""Inspect immutable image identity, match application bytes and re-run promotion policy."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

here=Path(__file__).resolve().parent
root=here.parents[1]
report=json.loads((here/"deployment.json").read_text())
image=report["image"]
digest=subprocess.check_output(["docker","image","inspect","--format={{.Id}}",image],text=True).strip()
assert digest.startswith("sha256:")
inventory=json.loads((here/"image-inventory.json").read_text())
files={p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes().replace(b"\r\n",b"\n")).hexdigest()
       for p in (root/"app").rglob("*.py")}
assert files==inventory["sources"]
gate=subprocess.run([sys.executable,str(root/"scripts/check_release_image.py"),digest],
                    stdout=subprocess.PIPE,text=True,timeout=220)
if not gate.stdout.strip():
    raise RuntimeError("Release gate did not produce inventory")
check=json.loads(gate.stdout)
assert check["image"]==digest
(here/"release-gate.json").write_text(json.dumps(check|{"exit_code":gate.returncode,
      "source_match":len(files),"release_allowed":gate.returncode==0 and check["findings"]==[]},indent=2))
print("Verified",len(files),"application files. Release gate returned",gate.returncode)
sys.exit(gate.returncode)
