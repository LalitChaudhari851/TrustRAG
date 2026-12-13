"""Descriptive paired comparisons, including calls where retrieval changed."""
from metrics import read,save,old
from collections import Counter

def compare(group):
    before="baseline" if group=="holdout" else old
    original=read(before+"/"+group+"/live.json")
    new=read("final/"+group+"/live.json")
    baseline=(read("answer-summary.json")["baseline_holdout"] if group=="holdout" else
              [x for x in read(old+"/answer-review.json") if x["group"]==group or
               (group=="alder" and x["group"]=="stream")])
    current=[x for x in read("review.json")["holdout" if group=="holdout" else "regression"] if x["group"]==group]
    docs=read("final/"+group+"/retrieval.json")["inputs"]["indexed"]
    prev=read(before+"/"+group+"/retrieval.json")["inputs"]["indexed"]
    assert docs==prev
    pairs=[]
    for a,b,x,y in zip(original,new,baseline,current,strict=True):
        assert a["id"]==b["id"]==x["id"]==y["id"] and a["query"]==b["query"] and a["route"]==b["route"]
        pairs.append(dict(id=a["id"],route=a["route"],positive=y["positive"],
            same_context=bool(a.get("generation") and b.get("generation") and a["sources"]==b["sources"]),
            before=x["outcome"],after=y["outcome"],original_sources=a["sources"],final_sources=b["sources"]))
    return pairs

pairs={g:compare(g) for g in ("alder","nacre","peregrine","holdout")}
save("paired.json",pairs)
for key,rows in pairs.items():
    print(key,Counter((r["before"],r["after"]) for r in rows if r["same_context"] and r["positive"]),
          [(r["id"],r["same_context"]) for r in rows if r["before"]!=r["after"]])
