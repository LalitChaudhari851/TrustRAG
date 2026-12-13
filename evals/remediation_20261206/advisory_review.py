"""Read public OSV package ranges for the archived Python package matches."""
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from packaging.utils import canonicalize_name
from packaging.version import Version, InvalidVersion

here = Path(__file__).resolve().parent
old = json.loads((here.parent/"independent_20261206/advisories.json").read_text())
jobs = [(name, data["version"], advisory) for name,data in old["matches"].items() for advisory in data["advisories"]]
def review(job):
    name,version,advisory = job
    row = {"package":name, "version":version, "id":advisory}
    try:
        with urllib.request.urlopen("https://api.osv.dev/v1/vulns/"+advisory,timeout=12) as r:
            data = json.load(r)
        matches = [p for p in data.get("affected",[]) if p["package"]["ecosystem"]=="PyPI"
                   and canonicalize_name(p["package"]["name"])==canonicalize_name(name)]
        row["withdrawn"]=bool(data.get("withdrawn"))
        row["ranges"]=[r for p in matches for r in p.get("ranges",[]) if r["type"] in ("ECOSYSTEM","SEMVER")]
        row["explicit_version"]=any(version in p.get("versions",[]) for p in matches)
        row["aliases"]=data.get("aliases",[])
        row["status"]="unresolved"
        affected = row["explicit_version"]
        for ranges in row["ranges"]:
            inside=False
            for ev in ranges["events"]:
                key,value=next(iter(ev.items()))
                if key=="introduced" and (value=="0" or Version(version)>=Version(value)): inside=True
                if key in ("fixed","limit") and Version(version)>=Version(value): inside=False
                if key=="last_affected" and Version(version)>Version(value): inside=False
            affected |= inside
        if row["withdrawn"]: row["status"]="withdrawn"
        elif affected: row["status"]="affected_by_published_range"
        elif row["ranges"]: row["status"]="outside_published_ranges"
    except Exception as exc:
        row["error"]=type(exc).__name__
        row["status"]="unresolved"
    return row
with ThreadPoolExecutor(max_workers=4) as pool:
    results=list(pool.map(review,jobs))
(here/"advisory-review.json").write_text(json.dumps(results,indent=2),encoding="utf8")
