"""Read-only source comparison. Print compact excerpts locally for evaluator review."""
from pathlib import Path
import json
import shutil
import tempfile
import sys
from qdrant_client import QdrantClient
sys.stdout.reconfigure(encoding="utf8")

out=Path(__file__).resolve().parent
cache=out.parents[1]/"scratch"
target=Path(tempfile.mkdtemp(dir=cache))/"snapshot"
shutil.copytree(cache/"readiness-ir/index",target)
client=QdrantClient(path=str(target))
points,_=client.scroll("enterprise_rag_v2",limit=1000,with_payload=True)
index={str(p.id):p.payload for p in points}
client.close()
rows=json.loads((out/"seed.json").read_text())
annotations={}
for r in rows:
    if r["split"]!="test" or not r["gold"]:
        continue
    print(r["id"])
    annotations[r["id"]] = {"gold":[[index[i].get("source"),index[i].get("section")] for i in r["gold"]],
        "returned":[[index[i].get("source"),index[i].get("section")] for i in r["final"]]}
    for gid in r["gold"]:
        doc=index[gid]
        print(doc.get("source"),doc.get("section")," ".join(doc["text"].split())[:210])
    print("returned",[(index[i].get("source"),index[i].get("section")) for i in r["final"][:2]])
(out/"label-sections.json").write_text(json.dumps(annotations,indent=2))
