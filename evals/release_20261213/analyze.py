"""Measure delivery and retrieval. Semantic judgments are a separate reviewed file."""
import json, math, re
from pathlib import Path
from statistics import mean
from collections import Counter
here=Path(__file__).resolve().parent
previous=here.parent/"engineering_20261213"

def read(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))

def save(name,v):
    (here/(name+".json")).write_text(json.dumps(v,indent=2),encoding="utf8")

def norm(s):
    return " ".join(s.replace("*","").replace("\x00","").casefold().split())

def dist(x):
    x=sorted(x)
    return [len(x)]+[round(x[math.ceil(len(x)*p)-1],2) if x else None for p in (.5,.95,.99)]

def timing(rows):
    v={"total":dist([r["ms"] for r in rows])}
    for k in ("search","generation","guard","rank"):
        v[k]=dist([sum(y.get("stream_total_ms",y["ms"]) for y in r[k]) for r in rows if r.get(k)])
    for k in ("first_token_ms","first_useful_ms"):
        v[k]=dist([r[k] for r in rows if k in r])
    for name,uses in [("guard_tokens",[c.get("usage") for r in rows for c in r.get("guard_calls",[])]),
                      ("generation_tokens",[r.get("usage") for r in rows if r.get("generation")])]:
        known=[u["total_tokens"] for u in uses if u and "total_tokens" in u]
        v[name]=[len(known),len(uses),sum(known)]
    v["failures"]=[r["id"] for r in rows if r.get("http")!=200 or r.get("error")]
    v["errors"]=dict(Counter(call["error"] for r in rows for k in ("generation","guard_calls","rank","search")
                              for call in r.get(k,[]) if call.get("error")))
    return v

def retrieval(folder):
    data=read(folder/"retrieval.json")
    labels={c["id"]:c for c in read(folder/"fixture.json")["cases"]}
    rows=data["rows"]
    assert len(rows)==len(labels)
    pos=[r for r in rows if labels[r["id"]]["gold"]]
    multi=[r for r in pos if len(labels[r["id"]]["gold"])>1]
    neg=[r for r in rows if r not in pos]
    def complete(r):
        return set(labels[r["id"]]["gold"])<=set(r["final"])
    v=dict(metrics=data["metrics"],ms=data["latency_ms"],multi=[sum(map(complete,multi)),len(multi)],
           empty=[sum(not r["final"] for r in neg),len(neg)],missing=[r["id"] for r in pos if not complete(r)])
    if (folder/"cards.json").exists():
        cards=read(folder/"cards.json")
        absent={}
        for r in pos:
            i=r["id"]
            text=norm(" ".join(d["content"] for d in cards[i]))
            absent[i]=[s for s in labels[i]["facts"] if norm(s) not in text]
        v["all_fact_spans"]=[sum(not x for x in absent.values()),len(pos)]
        v["absent"]={i:g for i,g in absent.items() if g}
        v["cards"]=sum(len(c) for c in cards.values())
        v["chars"]=sum(len(d["content"]) for c in cards.values() for d in c)
    return v

def hard():
    groups=read(here/"hard-v3.json")["records"]
    qrels={r["id"]:r["groups"] for r in groups if r["status"]=="source_reviewed"}
    result={}
    for d in (previous,here):
        if not (d/"seed.json").exists():continue
        rows=[r for r in read(d/"seed.json") if r["split"]=="test" and r["gold"]]
        assert len(rows)==16
        orig={r["id"]:len(set(r["final"][:5])&set(r["gold"]))/len(r["gold"]) for r in rows}
        revised={r["id"]:mean(bool(set(r["final"][:5])&set(g)) for g in qrels[r["id"]])
                 for r in rows if r["id"] in qrels}
        result[d.name]=dict(original=mean(orig.values()),revised=mean(revised.values()),per_query=revised)
    save("hard",result)

def main():
    results={}
    for arm in ["baseline","candidate"]:
        group={}
        combined=[]
        for name in ("alder","nacre","peregrine","holdout","meridian"):
            folder=(previous/"final" if arm=="baseline" and name!="meridian" else here/arm)/name
            if not (folder/"retrieval.json").exists():continue
            rows=read(folder/"live.json")
            v=group[name]=dict(retrieval=retrieval(folder),timing=timing(rows))
            if name!="meridian":combined.extend(rows)
            metrics=v["retrieval"]["metrics"]["final@5"]
            print(arm,name,round(metrics["recall"],4),round(metrics["precision_returned"],4),
                  v["retrieval"]["multi"],v["retrieval"].get("all_fact_spans"),v["timing"]["total"],v["timing"]["errors"])
        group["regression"]=timing(combined)
        results[arm]=group
    save("summary",results)
    hard()
if __name__=="__main__":
    main()
