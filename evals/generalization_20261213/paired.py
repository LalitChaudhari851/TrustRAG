"""Cross-check the two arms and identify changes without modifying source labels."""
from metrics import read,save,here,old,dist
from collections import Counter

arms=["baseline","candidate"]
review=read(here/"review.json")
prior=read(old/"review.json")["candidate"]
comparisons={}
for name in ("atlas","meridian","holdout","nacre","alder","peregrine"):
    initial=here/"baseline" if name=="atlas" else old/"candidate"
    a,b=initial/name, here/"candidate"/name
    first=(review["baseline"] if name=="atlas" else prior)[name]
    second=review["candidate"][name]
    assert read(a/"fixture.json")==read(b/"fixture.json")
    raw,now=[read(folder/"retrieval.json") for folder in [a,b]]
    unchanged=raw["inputs"]["indexed"]==now["inputs"]["indexed"]
    if name=="atlas":assert unchanged and read(a/"fixture.json")==read(here/"atlas.json")
    cases={x["id"]:x for x in read(b/"fixture.json")["cases"]}
    details={}
    for before,after in zip(raw["rows"],now["rows"],strict=True):
        i=before["id"]
        assert i==after["id"]
        details[i]=dict(before=before["final"],after=after["final"],same_raw=before["raw"]==after["raw"],
            expected_positions=[after["raw"].index(s)+1 if s in after["raw"] else None for s in cases[i]["gold"]])
    changes=[]
    for x,y in zip(first,second,strict=True):
        assert x["id"]==y["id"] and x["route"]==y["route"]
        if x["success"]!=y["success"]:
            changes.append(dict(id=x["id"],route=y["route"],before=x["outcome"],after=y["outcome"],gain=y["success"]))
    comparisons[name]=dict(identical_index=unchanged,same_raw=sum(d["same_raw"] for d in details.values()),
        count=len(details),changes=changes,details=details)
    print(name,unchanged,comparisons[name]["same_raw"],len(details),[(c["id"],c["gain"]) for c in changes])
seed={r["id"]:r for r in read(here/"seed.json")}
diff=[r["id"] for r in read(here/"image-ranking.json") if r["returned"]!=seed[r["id"]]["rank"][0]["selected"]]
print("Ranker differences",diff)
comparisons["image_ranker_diff"]=diff
save("paired",comparisons)
