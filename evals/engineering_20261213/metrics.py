"""Aggregate original ranks and revised source groups independently of answer judgments."""
import json
import math
from statistics import mean, median
from pathlib import Path
from collections import Counter

out = Path(__file__).resolve().parent
old = "../post_migration_20261212"
def read(name):
    return json.loads((out/name).read_text(encoding="utf-8-sig"))

def save(name, result):
    (out/name).write_text(json.dumps(result, indent=2), encoding="utf8")

def dist(values):
    a = sorted(values)
    return [len(a), *([round(a[math.ceil(p*len(a))-1], 2) for p in (.5, .95, .99)] if a else [None]*3)]

def retrieval(path):
    result = read(path+"/retrieval.json")
    labels = {c["id"]: c["gold"] for c in read(path+"/fixture.json")["cases"]}
    rows = result["rows"]
    assert len(rows)==len(labels) and all(r['http']==200 for r in rows)
    multi = [r for r in rows if len(labels[r["id"]])>1]
    negatives = [r for r in rows if not labels[r["id"]]]
    return dict(metrics=result["metrics"], ms=result["latency_ms"],
                multi=[sum(set(labels[r["id"]])<=set(r["final"]) for r in multi),len(multi)],
                missing={r["id"]:sorted(set(labels[r["id"]])-set(r["final"])) for r in rows
                         if set(labels[r["id"]])-set(r["final"])},
                negative_hits=[r["id"] for r in negatives if r["final"]],
                empty=[sum(not r["final"] for r in negatives),len(negatives)])

def hard(name):
    reviewed={r["id"]:r["groups"] for r in read("hard-v2.json") if r["status"]=="source_reviewed"}
    test=[r for r in read(name) if r["split"]=="test" and r["gold"]]
    original = {r["id"]:len(set(r["final"][:5])&set(r["gold"]))/len(r["gold"]) for r in test}
    revised = {r["id"]:mean(bool(set(group)&set(r["final"][:5])) for group in reviewed[r["id"]])
               for r in test if r["id"] in reviewed}
    return dict(original=original, original_mean=mean(original.values()), revised=revised,
                revised_mean=mean(revised.values()), revised_lower=sum(revised.values())/len(test),
                loss=dict(Counter(v for r in test for v in r["loss"].values())))

def timing(rows):
    res = {"total":dist([r["ms"] for r in rows])}
    for key in ["guard","search","rank","generation"]:
        res[key]=dist([sum(c.get("stream_total_ms",c["ms"]) for c in r[key]) for r in rows if r.get(key)])
    for key in ["first_token_ms","first_useful_ms"]:
        res[key]=dist([r[key] for r in rows if r.get(key)])
    for label,usage in [("guard_tokens",[g.get("usage") for r in rows for g in r.get("guard_calls",[])]),
                        ("answer_tokens",[r.get("usage") for r in rows if r.get("generation")])]:
        tokens=[u["total_tokens"] for u in usage if u and "total_tokens" in u]
        res[label]=[len(tokens),len(usage),sum(tokens)]
    res["failures"]=[r["id"] for r in rows if r["http"]!=200 or r.get("error")]
    return res

def main():
    summary={}
    for arm,groups in [(old,["alder","nacre","peregrine"]),("baseline",["holdout"]),
                       ("optimized",["alder","nacre","peregrine","holdout"]),
                       ("final",["alder","nacre","peregrine","holdout"])]:
        combined=[]
        summary[arm]={}
        for group in groups:
            path=arm+"/"+group
            if not (out/path/"behavior.json").exists():
                continue
            rows=read(path+"/live.json")
            if group!="holdout": combined+=rows
            summary[arm][group]=dict(retrieval=retrieval(path),timing=timing(rows))
        if combined:
            summary[arm]["combined"]=timing(combined)
    save("summary.json",summary)
    save("hard-summary.json",{"historical":hard(old+"/seed.json"), "replay":hard("seed.json")})
    for arm,groups in summary.items():
        for name,d in groups.items():
            if name=="combined":
                print(arm,d)
            else:
                r=d["retrieval"]
                print(arm,name, [round(r["metrics"][k+"@5"]["recall"],4) for k in ("raw","final")],
                      round(r["metrics"]["final@5"]["precision_returned"],4),r["missing"],r["empty"],r["multi"])
    print(read("hard-summary.json")["replay"])

if __name__=="__main__":
    main()
