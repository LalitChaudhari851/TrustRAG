"""Development only. Replay saved rankings to isolate selection without inference."""
from pathlib import Path
import sys,json,re
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]))
from app.services.retrieval.links import select_context
from app.services.retrieval.coverage import complement
def read(name):
    return json.loads((here/"baseline/lab"/(name+".json")).read_text(encoding="utf8"))
cases=read("fixture")["cases"]
pools={p["query"]:p for p in read("pools")}
def grade(c,docs):
    hits=set(d["source"] for d in docs)&set(c["gold"])
    text=" ".join(d["content"] for d in docs).casefold()
    return dict(sources=[d["source"] for d in docs],all_gold=set(c["gold"])==hits,
        precision=len(hits)/max(1,len(docs)),facts=all(s.casefold() in text for s in c["facts"]))
out=[]
for c in cases:
    q=c["query"]
    p=pools[q]
    raw=p["raw"]
    selected=[next(x for x in raw if x["id"]==i) for i in p["selected"]]
    extra=complement(q,raw,selected)
    revised=select_context(q,raw,selected,extra)
    if extra:selected.append(extra)
    row=dict(id=c["id"],kind=c["type"],old=grade(c,selected),new=grade(c,revised))
    out.append(row)
    if row["old"]!=row["new"] or not row["new"]["facts"]:
        print(c["id"],c["type"],row["old"]["sources"],"->",row["new"]["sources"],row["new"]["facts"])
for arm in ("old","new"):
    rows=[r[arm] for r in out if r["kind"]!="negative"]
    print(arm,len(rows),sum(r["facts"] for r in rows),sum(r["all_gold"] for r in rows),sum(r["precision"] for r in rows)/len(rows))
(here/"ablation.json").write_text(json.dumps(out,indent=2))
