"""Compare installed LiteLLM package files to the PyPI wheels on Windows and Linux."""
import base64
import csv
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path


def installed_hashes():
    from importlib.metadata import distribution
    dist = distribution("litellm")
    hashes = {}
    for entry in dist.files:
        name = str(entry).replace("\\", "/")
        if name.startswith("litellm/") and "__pycache__" not in name.split("/"):
            digest = hashlib.sha256(dist.locate_file(entry).read_bytes()).digest()
            hashes[name] = base64.urlsafe_b64encode(digest).decode().rstrip("=")
    return hashes


if __name__ == "__main__" and "--installed" in sys.argv:
    print(json.dumps(installed_hashes()))
    sys.exit(0)

out = Path(__file__).resolve().parent
version = "1.113.0"
with urllib.request.urlopen(f"https://pypi.org/pypi/litellm/{version}/json", timeout=30) as r:
    release = json.load(r)
image = json.loads((out/"image/deployment.json").read_text())["image"]
report = {}
for platform, suffix in [("windows", "win_amd64.whl"), ("linux", "manylinux_2_28_x86_64.whl")]:
    artifact = next(f for f in release["urls"] if f["filename"].endswith(suffix))
    with tempfile.TemporaryFile() as temp, urllib.request.urlopen(artifact["url"], timeout=90) as response:
        h = hashlib.sha256()
        while chunk := response.read(1024*1024):
            temp.write(chunk)
            h.update(chunk)
        if h.hexdigest() != artifact["digests"]["sha256"]:
            raise ValueError("Downloaded wheel checksum mismatch")
        with zipfile.ZipFile(temp) as wheel:
            record = next(n for n in wheel.namelist() if n.endswith(".dist-info/RECORD"))
            expected = {p: digest.removeprefix("sha256=")
                        for p, digest, size in csv.reader(io.StringIO(wheel.read(record).decode()))
                        if p.startswith("litellm/") and digest}
            tokenizer = "litellm/litellm_core_utils/tokenizers/9b5ad71b2ce5302211f9c61530b329a4922fc6a4"
            lf_hash = hashlib.sha256(wheel.read(tokenizer).replace(b"\r\n", b"\n")).digest()
    if platform == "windows":
        installed = installed_hashes()
    else:
        cmd = ["docker","run","--rm","--network","none","--mount",
               f"type=bind,source={Path(__file__).resolve()},target=/tmp/verify.py,readonly",
               image,"python","/tmp/verify.py","--installed"]
        installed = json.loads(subprocess.check_output(cmd))
    mismatches = sorted(k for k in set(expected) | set(installed) if installed.get(k) != expected.get(k))
    normalized = [tokenizer] if (platform == "windows" and tokenizer in mismatches and
        installed.get(tokenizer) == base64.urlsafe_b64encode(lf_hash).decode().rstrip("=")) else []
    report[platform] = {"wheel": artifact["filename"], "verified_wheel_sha256": h.hexdigest(),
                        "package_files": len(expected), "byte_mismatches": mismatches,
                        "verified_crlf_to_lf": normalized,
                        "unexplained_mismatches": sorted(set(mismatches) - set(normalized))}
(out/"wheel-verification.json").write_text(json.dumps(report, indent=2))
sys.exit(any(r["unexplained_mismatches"] for r in report.values()))
