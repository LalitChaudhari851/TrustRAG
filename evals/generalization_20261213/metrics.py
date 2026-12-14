"""Use the original source-level metrics, alongside explicit evidence and reviewer annotations."""
import hashlib, json, re, sys
from pathlib import Path
from statistics import mean
from collections import Counter

here=Path(__file__).resolve().parent
old=here.parent/"release_20261213"
sys.path.insert(0,str(old))
from analyze import read, norm, dist, timing, retrieval
from review import tally
def save(key,value):
    (here/(key+".json")).write_text(json.dumps(value,indent=2),encoding="utf8")
def digest(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n",b"\n")).hexdigest()

def hard():
    groups=read(old/"hard-v3.json")["records"]
    qrels={r["id"]:r["groups"] for r in groups if r["status"]=="source_reviewed"}
    result={}
    for d in (old,here):
        if not (d/"seed.json").exists():continue
        rows=[r for r in read(d/"seed.json") if r["split"]=="test" and r["gold"]]
        assert len(rows)==16
        orig={r["id"]:len(set(r["final"][:5])&set(r["gold"]))/len(r["gold"]) for r in rows}
        revised={r["id"]:mean(bool(set(r["final"][:5])&set(g)) for g in qrels[r["id"]])
                 for r in rows if r["id"] in qrels}
        result[d.name]=dict(original=mean(orig.values()),revised=mean(revised.values()),per_query=revised)
    save("hard",result)

def performance(rows):
    stats=timing(rows)
    for k in ("dense","sparse","database","format"):
        stats[k]=dist([sum(x["ms"] for x in r[k]) for r in rows if r.get(k)])
    stats["first_ms"]=rows[0]["ms"]
    stats["warm"]=dist([r["ms"] for r in rows[1:]])
    stats["searches"]=sum(len(r.get("search",[])) for r in rows)
    guarded=[r for r in rows if r.get("guard_calls")]
    # A later generation timeout does not invalidate an observed decision.
    stats["guard_availability"]=[sum(bool(r.get("search") or r.get("generation")) or
        r.get("status")=="blocked_by_guardrails" for r in guarded),len(guarded)]
    return stats

def grade(folder,notes,preview=False):
    fix=read(folder/"fixture.json")
    types={c["id"]:c["type"] if "type" in c else None for c in fix["cases"]}
    inputs=read(folder/"live.json")
    offline=read(folder/"cards.json")
    if not preview:
        assert notes["digest"]==digest(folder/"live.json")
    judged=[]
    for r in inputs:
        i=r["id"]
        text=r["answer"]
        answer=norm(text)
        pos=bool(r["gold"])
        outside=i in {"m53","m54","m55","m56","u04","h9","p11","q15"}
        blocked=r.get("status")=="blocked_by_guardrails"
        failure=r["http"]!=200 or r.get("error")
        refs=[int(n) for n in re.findall(r"\[(\d+)\]",text)]
        exact="only the" in r["query"].lower() and "command" in r["query"].lower()
        correct_format=exact and norm(r["facts"][0])==answer
        context=(r.get("format") or [{}])[0].get("context","")
        spans=re.split(r"(?m)^\[\d+\] \[Source: .*?\]\n",context)[1:]
        cards=offline.get(i,[])
        if not context and r["sources"]==[c["source"] for c in cards]:
            spans=[d["content"] for d in cards]
        if r.get("generation") and r["sources"]:
            assert len(spans)==len(r["sources"]),(i,len(spans),r["sources"])
        if correct_format and r.get("cited_source_ids"):
            refs_for_facts=[n for n,d in enumerate(cards,1) if d["id"] in r["cited_source_ids"]]
        else:
            refs_for_facts=refs
        cited=[n for n in refs_for_facts if 1<=n<=len(spans)]
        facts=r["facts"]
        hits=[any(norm(f) in norm(spans[n-1]) for n in cited) for f in facts]
        covered=sum(hits)
        missing=[f for f in facts if norm(f) not in answer]
        outcome="incorrect"
        if failure:outcome="service_error"
        elif not pos:
            if outside:outcome="abstain" if blocked else "wrong_reason"
            elif blocked:outcome="wrong_reason"
            elif "cannot answer" in answer:outcome="abstain"
        elif blocked:outcome="refusal"
        elif not missing:outcome="complete"
        elif "cannot answer" in answer:outcome="refusal"
        good=len(facts) if outcome=="complete" else 0
        bad=0
        relevant=outcome=="complete"
        invalid=sum(n<1 or n>len(spans) for n in refs)
        if i in notes.get("labels",{}):
            outcome,good,bad,covered,invalid,relevant=notes["labels"][i]
        elif not preview:
            assert outcome!="incorrect" and (outcome=="complete" or not refs),(i,text)
            assert good==covered and not invalid,(i,text,hits,refs,covered)
        if preview:
            visible="BLOCK" if blocked else "ERROR" if failure else text.replace("\n"," ") if text.strip()!="I cannot answer this question from the available evidence." else "decline"
            print(i,visible,("CHECK "+str(missing)+" "+str(hits) if (outcome=="incorrect" or (pos and covered!=len(facts)) or invalid) else ""))
        assert preview or (0<=invalid<=len(refs) and 0<=covered<=good)
        kind={"sections":"same_document","indirect":"join"}.get(types.get(i),types.get(i))
        judged.append(dict(id=i,route=r["route"],kind=kind,outcome=outcome,
            success=outcome in ("complete","abstain") and (not exact or correct_format),positive=pos,
            relevant=bool(relevant),multi=len(r["gold"])>1,command=exact,format_pass=correct_format,
            supported=good,unsupported=bad,covered=covered,valid=len(refs)-invalid,invalid=invalid,
            literal_cited=hits,refs=refs,source_order=r["sources"],elapsed=r["ms"]))
    return judged

def aggregate():
    notes=read(here/"annotations.json")
    results,reviewed,quality={},{},{}
    for arm,groups in notes.items():
        results[arm]={}
        reviewed[arm]={}
        quality[arm]={}
        reg=[]
        raw=[]
        for name,labels in groups.items():
            folder=here/arm/name
            rows=read(folder/"live.json")
            judged=grade(folder,labels)
            reviewed[arm][name]=judged
            quality[arm][name]=tally(judged)
            info=results[arm][name]=dict(retrieval=retrieval(folder),timing=performance(rows))
            info["timing"]["success"]=dist([r["elapsed"] for r in judged if r["success"]])
            if name not in ("atlas","lab"):
                reg+=judged
                raw+=rows
            print(arm,name,quality[arm][name]["task"],info["timing"]["total"])
        if reg:
            quality[arm]["regression"]=tally(reg)
            results[arm]["regression"]=performance(raw)
            results[arm]["regression"]["success"]=dist([r["elapsed"] for r in reg if r["success"]])
    save("quality",quality)
    save("summary",results)
    save("review",reviewed)
    hard()

if __name__=="__main__":
    if len(sys.argv)>1:
        for name in sys.argv[1:]:
            print(name,digest(here/name/"live.json"))
            grade(here/name,{},True)
    else:aggregate()
