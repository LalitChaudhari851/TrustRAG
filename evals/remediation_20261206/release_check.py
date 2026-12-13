"""Check release availability for fixed boundaries found in the installed-version advisory review."""
import json
import urllib.request
from pathlib import Path
from packaging.version import Version
from concurrent.futures import ThreadPoolExecutor
here=Path(__file__).resolve().parent
rows=json.loads((here/"advisory-review.json").read_text())
def check(name):
    fixes={e["fixed"] for row in rows if row["package"]==name for r in row.get("ranges",[])
           for e in r["events"] if "fixed" in e}
    target=max(fixes,key=Version) if fixes else None
    try:
        with urllib.request.urlopen("https://pypi.org/pypi/"+name+"/json",timeout=15) as r:
            meta=json.load(r)
        return {"name":name,"highest_recorded_fix":target,"registry_latest":meta["info"]["version"],
                "target_available":bool(meta["releases"].get(target)),
                "target_upload":next((p["upload_time_iso_8601"] for p in meta["releases"].get(target,[])),None)}
    except Exception as e:
        return {"name":name,"highest_recorded_fix":target,"error":type(e).__name__}
with ThreadPoolExecutor(max_workers=4) as pool:
    out=list(pool.map(check,sorted({row["package"] for row in rows})))
(here/"available-fixes.json").write_text(json.dumps(out,indent=2),encoding="utf8")
