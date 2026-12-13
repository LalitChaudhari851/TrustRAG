"""Print the Linux API image inventory to stdout when run inside the container."""
import hashlib
import json
import os
from importlib.metadata import distributions
from pathlib import Path

root = Path("/app")
sources = {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
           for p in (root/"app").rglob("*.py")}
print(json.dumps({"uid": os.geteuid(), "sources": sources,
                  "packages": {d.metadata["Name"]: d.version for d in distributions()}}, indent=2))
