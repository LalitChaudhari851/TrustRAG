"""Record PyPI release hashes and exact-version OSV results without importing the SDK."""
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

version = "1.113.0"
release_url = f"https://pypi.org/pypi/litellm/{version}/json"
with urllib.request.urlopen(release_url, timeout=30) as response:
    release = json.load(response)
query = {"queries": [{"package": {"name": "litellm", "ecosystem": "PyPI"}, "version": version}]}
req = urllib.request.Request("https://api.osv.dev/v1/querybatch", json.dumps(query).encode(),
                             {"Content-Type": "application/json"})
with urllib.request.urlopen(req, timeout=30) as response:
    result = json.load(response)
report = {"checked_utc": datetime.now(timezone.utc).isoformat(), "source": release_url,
          "version": version, "osv": result["results"][0].get("vulns", []),
          "pypi_vulnerabilities": release["vulnerabilities"],
          "wheels": {f["filename"]: {"sha256": f["digests"]["sha256"], "yanked": f["yanked"]}
                     for f in release["urls"] if f["packagetype"] == "bdist_wheel"}}
Path(__file__).with_name("package-check.json").write_text(json.dumps(report, indent=2), encoding="utf8")
