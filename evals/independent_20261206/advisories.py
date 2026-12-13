"""Check installed Linux image packages against the public OSV PyPI advisory feed."""
import datetime
import json
import urllib.request
from pathlib import Path

here=Path(__file__).resolve().parent
packages=json.loads((here/"image-inventory.json").read_text(encoding="utf-8-sig"))["packages"]
items=sorted(packages.items())
out={"checked_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),"inventory_count":len(items),"checked":0,"matches":{}}
for i in range(0,len(items),75):
    batch=items[i:i+75]
    query={"queries":[{"package":{"name":name,"ecosystem":"PyPI"},"version":version} for name,version in batch]}
    req=urllib.request.Request("https://api.osv.dev/v1/querybatch",json.dumps(query).encode(),{"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=40) as r: rows=json.load(r)["results"]
    assert len(rows)==len(batch)
    for (name,version),row in zip(batch,rows):
        if row.get("vulns"): out["matches"][name]={"version":version,"advisories":[x["id"] for x in row["vulns"]]}
    out["checked"]+=len(batch)
    (here/"advisories.json").write_text(json.dumps(out,indent=2),encoding="utf8")
print(out["checked"],"package versions checked;",len(out["matches"]),"with advisory matches")

