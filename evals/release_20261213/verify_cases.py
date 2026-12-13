"""Freeze source ranks and observed delivery for before/after comparisons."""
from analyze import read,here,save,timing,norm
import re

def compare():
    sides=["baseline","candidate"]
    group="meridian"
    fixtures=[read(here/arm/group/"fixture.json") for arm in sides]
    assert fixtures[0]==fixtures[1]==read(here/"meridian.json")
    observations=[read(here/arm/group/"live.json") for arm in sides]
    results=[read(here/arm/group/"retrieval.json") for arm in sides]
    spans=[read(here/arm/group/"cards.json") for arm in sides]
    assert results[0]["inputs"]["indexed"]==results[1]["inputs"]["indexed"]
    judged=read(here/"review.json")
    rows=[]
    for i,c in enumerate(fixtures[0]["cases"]):
        row={k:c[k] for k in ("id","type","facts","gold")}
        for j,arm in enumerate(sides):
            live=observations[j][i]
            retrieval=results[j]["rows"][i]
            labels=judged[arm][group][i]
            assert live["id"]==retrieval["id"]==labels["id"]==c["id"]
            cards=spans[j][c["id"]]
            refs=[int(t) for t in re.findall(r"\[(\d+)\]",live["answer"])]
            ids=live.get("cited_source_ids") or []
            matched=live["sources"]==retrieval["final"]
            linked=[k+1 for k,d in enumerate(cards) if d["id"] in ids] if matched else []
            row[arm]=dict(status=labels["outcome"],source_order_matches=matched,
                before=[retrieval["raw"].index(src)+1 if src in retrieval["raw"] else None for src in c["gold"]],
                final=retrieval["final"],inline=refs,linked=linked,
                facts_in_cited_passages=[any(norm(fact) in norm(cards[n-1]["content"]) for n in linked)
                    for fact in c["facts"]],chars=sum(len(d["content"]) for d in cards))
        rows.append(row)
    save("paired",rows)
    print("Changes",[(r["id"],r["baseline"]["status"],r["candidate"]["status"]) for r in rows if r["baseline"]["status"]!=r["candidate"]["status"]])
    for arm in sides:
        print(arm,"source-order mismatch", [r["id"] for r in rows if not r[arm]["source_order_matches"]])
        print("Fact checks required", [r["id"] for r in rows if r[arm]["status"]=="complete" and not all(r[arm]["facts_in_cited_passages"])])
        print("Raw ranks missing joins",[(r["id"],r[arm]["before"]) for r in rows if r["type"]=="join"])
    print("Selection changes",[r["id"] for r in rows if r["baseline"]["final"]!=r["candidate"]["final"]])
if __name__=="__main__":
    compare()
