"""Compare identical authorized pools, retaining all negative queries."""
import json
from pathlib import Path
from statistics import mean
import sys

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]))
from app.services.retrieval.coverage import complement

results={}
for group in ("development","alder","nacre","peregrine"):
    trials=[]
    for r in json.loads((here/(group+"-pool.json")).read_text()):
        original=r["ranked"]
        if group!="development":
            reference=here.parent/"post_migration_20261212"/group/"retrieval.json"
            original=next(row["final"] for row in json.loads(reference.read_text())["rows"] if row["id"]==r["id"])
        selected=[next(d for d in r["docs"] if d["source"]==s) for s in original]
        extra=complement(r["query"],r["docs"],selected)
        options={"original":original,"widen":list(dict.fromkeys(original+r["raw"][:5]))[:5] if original else [],
                 "linked":original+([extra["source"]] if extra else [])}
        trials.append(dict(id=r["id"],gold=r["gold"],**options))
    results[group]=trials
    for method in ("original","widen","linked"):
        pos=[r for r in trials if r["gold"]]
        print(group,method,sum(set(r["gold"])<=set(r[method]) for r in pos),
              round(mean(len(set(r["gold"]) & set(r[method]))/max(1,len(r[method])) for r in pos),3),
              [r["id"] for r in trials if r[method]!=r["original"]])
(here/"alternatives.json").write_text(json.dumps(results,indent=2))
