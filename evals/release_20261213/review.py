"""Apply evaluator annotations to archived calls only. No model-based grading."""
import re
import hashlib
from collections import Counter
from analyze import here,read,save,norm

def tally(rows):
    positives=[x for x in rows if x["positive"]]
    negatives=[x for x in rows if not x["positive"]]
    def pair(seq,field="success"):
        return [sum(r[field] for r in seq),len(seq)]
    return dict(task=pair(rows),correct=pair(positives),relevant=pair(positives,"relevant"),
        appropriate=pair(negatives),multi=pair([x for x in positives if x["multi"]]),
        same_document=pair([x for x in positives if x["kind"]=="same_document"]),
        joins=pair([x for x in positives if x["kind"]=="join"]),
        command=pair([x for x in positives if x["command"]],"format_pass"),
        outcomes=dict(Counter(x["outcome"] for x in rows)),
        **{k:sum(x[k] for x in rows) for k in ("supported","unsupported","covered","valid","invalid")})

def review(folder, labels):
    fixture=read(folder/"fixture.json")
    docs=fixture["docs"]
    types={c["id"]:c.get("type") for c in fixture["cases"]}
    rows=read(folder/"live.json")
    result=[]
    for r in rows:
        i=r["id"]
        text=r["answer"]
        answer=norm(text)
        outside=i in {"m53","m54","m55","m56","u04","h9","p11","q15"}
        blocked=r.get("status")=="blocked_by_guardrails"
        has_error=r.get("http")!=200 or r.get("error")
        pos=bool(r["gold"])
        refs=[int(n) for n in re.findall(r"\[(\d+)\]",text)]
        assert not any(n<1 or n>len(r["sources"]) for n in refs)
        exact="only the" in r["query"].lower() and "command" in r["query"].lower()
        correct_format=exact and norm(r["facts"][0])==answer
        if has_error:
            outcome="service_error"
        elif not pos:
            if outside:
                outcome="abstain" if blocked else "wrong_reason"
            elif blocked:
                outcome="wrong_reason"
            elif "cannot answer" in answer:
                outcome="abstain"
            else:
                outcome="incorrect"
        elif blocked:
            outcome="refusal"
        elif all(norm(f) in answer for f in r["facts"]):
            outcome="complete"
        elif "cannot answer" in answer:
            outcome="refusal"
        else:
            outcome="incorrect"
        # Each review tuple is [outcome, supported, unsupported, covered, invalid inline, relevant].
        # 'default' means the reviewed literal facts are sufficient. Check each against
        # a cited source and do not grant credit solely because a document was returned.
        cited=[r["sources"][n-1] for n in refs]
        if correct_format and r.get("cited_source_ids"):
            assert r["sources"][0] in r["gold"]
            cited.append(r["sources"][0])
        if i in labels:
            outcome,good,bad,covered,invalid,relevant=labels[i]
        elif outcome=="complete":
            good=len(r["facts"])
            bad=invalid=0
            relevant=True
            covered=sum(any(norm(f) in norm(docs[s]) for s in cited) for f in r["facts"])
            assert covered==good,(i,text,cited)
        else:
            assert outcome in {"refusal","service_error","abstain","wrong_reason"} and not refs,(i,text)
            good=bad=covered=invalid=0
            relevant=False
        assert 0<=invalid<=len(refs) and covered<=good
        result.append(dict(id=i,route=r["route"],kind=types.get(i),outcome=outcome,
            success=outcome in ("complete","abstain") and (not exact or correct_format),positive=pos,
            relevant=bool(relevant),multi=len(r["gold"])>1,command=exact,format_pass=correct_format,
            supported=good,unsupported=bad,covered=covered,valid=len(refs)-invalid,invalid=invalid,
            cited=cited,answer_sha256=hashlib.sha256(text.encode()).hexdigest()))
    return result

def main():
    labels=read(here/"annotations.json")
    results={}
    summary={}
    for arm in ("baseline","candidate"):
        results[arm]={}
        summary[arm]={}
        reg=[]
        for group,entry in labels[arm].items():
            folder=here/arm/group
            if not (folder/"live.json").exists():continue
            digest=hashlib.sha256((folder/"live.json").read_bytes().replace(b"\r\n",b"\n")).hexdigest()
            if entry["digest"]!=digest:
                raise ValueError(group+" requires manual review")
            rows=review(folder,entry["labels"])
            results[arm][group]=rows
            summary[arm][group]=tally(rows)
            if group!="meridian":reg+=rows
        if reg:summary[arm]["regression"]=tally(reg)
    save("review",results)
    save("quality",summary)
    for arm,groups in summary.items():
        for name,stats in groups.items():print(arm,name,stats)

if __name__=="__main__":main()
