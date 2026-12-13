"""Aggregate the unchanged audit protocol and both retrieval cohorts from raw per-query data."""
import collections
import json
import math
import statistics
import xml.etree.ElementTree as ET
from pathlib import Path
here=Path(__file__).resolve().parent
base=here.parent/"independent_20261206"
def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))
def pct(xs,q):
    return sorted(xs)[math.ceil(q*len(xs)/100)-1] if xs else None
def retrieval(path):
    data=read(path/"retrieval.json")
    cases=read(path/"fixture.json")["cases"]
    rows={r["id"]:r for r in data["rows"]}
    multi=[c for c in cases if len(c["gold"])>1]
    negatives=[c for c in cases if not c["gold"]]
    return {"metrics":data["metrics"],"latency_ms":data["latency_ms"],
            "complete_multi":[sum(set(c["gold"])<=set(rows[c["id"]]["final"]) for c in multi),len(multi)],
            "empty_negative":[sum(not rows[c["id"]]["final"] for c in negatives),len(negatives)],
            "misses":[{"id":c["id"],"required":c["gold"],"returned":rows[c["id"]]["final"]} for c in cases
                      if not set(c["gold"])<=set(rows[c["id"]]["final"]) or (not c["gold"] and rows[c["id"]]["final"])]}
def policy(path):
    records=read(path/"policy.json")
    return {"counts":dict(collections.Counter(r["expected"]+"-"+r["observed"] for r in records)),
            "wall_ms":{str(p):pct([r["ms"] for r in records],p) for p in (50,95,99)}}
result={"baseline":retrieval(base),"repeat":retrieval(here/"repeat"),"heldout":retrieval(here/"heldout"),
        "policy_before":policy(base),"policy_after":policy(here/"repeat"),"development_and_test":{}}
for split,filename in [("dev","candidate-depth.json"),("test","candidate-depth-test.json")]:
    rows=read(here/filename)
    arms={}
    for depth in [15,30]:
        group=[r for r in rows if r["depth"]==depth]
        metrics={k:statistics.mean(r["metrics"][k] for r in group if k in r["metrics"]) for k in
                 ["recall@5","precision@5_fixed","mrr@5","ndcg@5"]}
        metrics.update(candidate_gold_hits=sum(r["candidate_hits"] for r in group),
                       zero_returned=sum(r["returned"]==0 for r in group))
        arms[str(depth)] = metrics
    result["development_and_test"][split]=arms
result["live"]={}
for label,path in [("primary",here/"repeat/live.json"),("stream",here/"repeat/live-stream.json"),("holdout",here/"heldout/live.json")]:
    rows=read(path)
    result["live"][label]={"calls":len(rows),"ids":[r["id"] for r in rows],"http":dict(collections.Counter(r["http"] for r in rows)),
         "sse_errors":sum(bool(r.get("error")) for r in rows),"guard_p50_ms":pct([r["guard_ms"] for r in rows if "guard_ms" in r],50)}
tests=list(ET.parse(here/"final-suite.xml").getroot().iter("testcase"))
result["tests"]={"count":len(tests),"failed":[r.get("name") for r in tests if r.find("failure") is not None or r.find("error") is not None],
                 "skipped":[r.get("name") for r in tests if r.find("skipped") is not None]}
(here/"summary.json").write_text(json.dumps(result,indent=2),encoding="utf8")
