"""Collect the final image's installed versions and compare all of them against OSV."""
import json
import os
import subprocess
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

here=Path(__file__).resolve().parent
out=Path(os.getenv("TRUSTRAG_RESULTS_DIR", here))
run=json.loads((out/"deployment.json").read_text())
assert run["checks"].get("production_dockerfile_built")
capture=here.parent/"independent_20261206/capture_image.py"
command=["docker","run","--rm","--network","none","--mount",f"type=bind,source={capture},target=/tmp/inventory.py,readonly",
         run["image"],"python","/tmp/inventory.py"]
inventory=json.loads(subprocess.check_output(command,text=True))
(out/"image-inventory.json").write_text(json.dumps(inventory,indent=2))
packages=sorted(inventory["packages"].items())
result={"timestamp":datetime.now(timezone.utc).isoformat(),"checked":0,"matches":{}}
for i in range(0,len(packages),60):
    batch=packages[i:i+60]
    body={"queries":[{"package":{"name":name,"ecosystem":"PyPI"},"version":v} for name,v in batch]}
    req=urllib.request.Request("https://api.osv.dev/v1/querybatch",json.dumps(body).encode(),{"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=30) as response:
        rows=json.load(response)["results"]
    for (name,version),row in zip(batch,rows,strict=True):
        if row.get("vulns"):
            result["matches"][name]={"version":version,"ids":[v["id"] for v in row["vulns"]]}
    result["checked"]+=len(batch)
    (out/"image-advisories.json").write_text(json.dumps(result,indent=2))
print(result["checked"],"checked;",len(result["matches"]),"versions matched")

fixture = here.parents[1]/"scratch/readiness-ir"
dataset = here.parent/"data/retrieval_golden_seed_v1.json"
ranking_command = ["docker","run","--rm","--network","none",
                   "--mount",f"type=bind,source={fixture},target=/fixture,readonly",
                   "--mount",f"type=bind,source={dataset},target=/dataset.json,readonly",
                   "--mount",f"type=bind,source={here/'image_ranking.py'},target=/tmp/ranking.py,readonly",
                   run["image"],"python","/tmp/ranking.py"]
output=subprocess.check_output(ranking_command,text=True,encoding="utf8",errors="replace",timeout=900)
rows=json.loads(next(line.removeprefix("AUDIT_JSON=") for line in output.splitlines() if line.startswith("AUDIT_JSON=")))
(out/"image-ranking.json").write_text(json.dumps(rows,indent=2))
