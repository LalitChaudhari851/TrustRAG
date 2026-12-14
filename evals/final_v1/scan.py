"""Inventory and check each immutable local image without running the app."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parents[1]
sys.path.insert(0, str(root / "scripts"))
from check_release_image import inspect_image


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, timeout=180).strip()


def digest(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


rejected = []
dependency_check = """
import importlib.metadata as metadata
import json
from packaging.requirements import Requirement
issues = []
for package in metadata.distributions():
    for item in package.requires or ():
        req = Requirement(item)
        if req.marker and not req.marker.evaluate({"extra": ""}):
            continue
        try:
            installed = metadata.version(req.name)
        except metadata.PackageNotFoundError:
            installed = None
        if not installed or not req.specifier.contains(installed, prereleases=True):
            issues.append([package.name, str(req), installed])
print(json.dumps(issues))
"""
for component in sys.argv[1:] or ("api", "ui"):
    assert component in ("api", "ui")
    image, items = inspect_image("trustrag-" + component + ":v1-review")

    def run(*args):
        return docker(
            "run", "--rm", "--network", "none", "--entrypoint", "python", image, *args
        )

    files = (
        sorted((root / "app").rglob("*.py"))
        if component == "api"
        else [root / "ui/app.py"]
    )
    expected = {f.relative_to(root).as_posix(): digest(f) for f in files}
    code = (
        'import hashlib,json,pathlib;print(json.dumps({k:hashlib.sha256(pathlib.Path(k).read_bytes().replace(b"\\r\\n",b"\\n")).hexdigest() for k in '
        + repr(list(expected))
        + "}))"
    )
    if component == "ui":
        code = code.replace("Path(k)", "Path(k[3:])")
    sources = json.loads(run("-c", code))
    record = dict(
        component=component,
        digest=image,
        packages=dict(items),
        uid=run("-c", "import os;print(os.getuid())"),
        dependency_issues=json.loads(run("-c", dependency_check)),
        match=expected == sources,
        files=sources,
        bytes=int(docker("image", "inspect", "--format={{.Size}}", image)),
    )
    (here / (component + "-inventory.json")).write_text(json.dumps(record, indent=2))
    assert sources == expected and record["uid"] != "0"
    gate = subprocess.run(
        [sys.executable, str(root / "scripts/check_release_image.py"), image]
        + (["--ui"] if component == "ui" else []),
        capture_output=True,
        text=True,
    )
    if not gate.stdout.strip():
        raise RuntimeError("No gate inventory: " + gate.stderr[-280:])
    obj = json.loads(gate.stdout)
    assert obj["image"] == image and obj["checked"] == len(items)
    obj["exit_code"] = gate.returncode
    (here / (component + "-gate.json")).write_text(json.dumps(obj, indent=2))
    print(
        component,
        record["dependency_issues"],
        len(sources),
        "files",
        len(items),
        "packages",
        "orjson" in record["packages"],
        "gate",
        gate.returncode,
        flush=True,
    )
    assert not record["dependency_issues"] and "pip" not in record["packages"]
    if gate.returncode:
        rejected.append(component)
sys.exit(int(bool(rejected)))
