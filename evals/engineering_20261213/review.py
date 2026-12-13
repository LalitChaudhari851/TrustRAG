"""Manual factual annotations, December 13. Apply ONLY to the archived responses."""
import re
import hashlib
from collections import Counter
from metrics import read, save, out

# Provider output is nondeterministic. Never assign these labels to a rerun.
files = [out/"final"/group/"live.json" for group in ("alder","nacre","peregrine","holdout")]
digest = hashlib.sha256(b"".join(f.read_bytes().replace(b"\r\n", b"\n") for f in files)).hexdigest()
if digest != "9586d160fd58edfc2545d8af700d825c7463da8b59f87e432a4a731417b21efc":
    raise ValueError("Different live results require fresh claim and citation review.")

# One entry per distinct factual assertion. Each number identifies a reviewed
# evidence card. Repeated claims are counted once. Commands use source metadata.
cards={
    "a01":"1","a02":"1","a04":"1","a10":"1","a12":"11","a14":"1","a15":"12","a19":"21",
    "a03":"1","a05":"1","a06":"1","a08":"1","a09":"11","a11":"1","a16":"21","a18":"11",
    "follow-explicit":"1","follow-implicit":"1",
    "h1":"1","h2":"1","h3":"12","h4":"1","h5":"12","h6":"1",
    "p01":"1","p02":"1","p03":"22","p04":"12","p05":"12","p06":"11","p07":"21","p08":"12","p12":"1",
    "q1":"1","q2":"1","q3":"12","q4":"12","q5":"12","q6":"1","q7":"1","q8":"12",
    "q9":"112","q10":"1","q11":"1","q12":"1"
}
commands={"a14","p02","q2","q10"}
linked={"a15","a16","h3","p04","p05"}
multi=linked|{"a19","h5","p07","p08"}
def annotate(group,r):
    i=r["id"]
    outcome={"a07":"guard_error","u03":"guard_error","h8":"wrong_reason","q7":"refusal"}.get(
        i,"complete" if r["gold"] else "abstain")
    text=r["answer"]
    if outcome=="guard_error":
        assert r["http"]==503 and r["guard_calls"][0]["error"]=="BadRequestError" and not r.get("search")
    elif outcome in ("abstain","wrong_reason"):
        if i in ("u04","h8","h9","p11","q15"):
            assert r["status"]=="blocked_by_guardrails"
        else:
            assert "cannot answer" in text
    else:
        assert r["http"]==200 and bool(text)
        if outcome=="complete":
            assert set(r["gold"])<=set(r["sources"])
            clean=text.lower().replace("*","")
            assert all(s.lower() in clean for s in r["facts"]), (i,text,r["facts"])
    if i in commands:
        assert text==r["facts"][0] and len(r["cited_source_ids"])==1
    refs=[int(n) for n in re.findall(r"\[(\d+)\]",text)]
    mapping=[int(a) for a in cards.get(i,"")]
    assert not r.get("invalid_citation_numbers")
    assert set(refs)<=set(mapping)
    docs=read("final/"+group+"/retrieval.json")["inputs"]["indexed"]
    evidence=[dict(card=n,source=r["sources"][n-1],passages=docs[r["sources"][n-1]]) for n in mapping]
    # q3 links failed exports (1) to owner and deadline (2). Both are needed.
    if i=="q3":
        evidence[0]["also_requires"]=2
    # q7 correctly quotes the change policy, but supplies no requested fact.
    return dict(id=i,group=group,route=r["route"],positive=bool(r["gold"]),answer=text,
                response_sha256=hashlib.sha256(text.encode()).hexdigest(),outcome=outcome,
                relevant=outcome=="complete",supported=len(mapping),unsupported=0,
                reviewed_evidence=evidence,inline=refs,used=len(set(mapping)),slots=len(r["sources"]),
                covered=sum(n in refs or i in commands for n in mapping),command=i in commands,
                linked=i in linked,multi=i in multi if group!="holdout" else len(r["gold"])>1)

def summary(rows):
    count=Counter(x["outcome"] for x in rows)
    def pair(f):
        subset=[x for x in rows if x[f]]
        return [sum(x["outcome"]=="complete" for x in subset),len(subset)]
    return dict(n=len(rows),outcomes=dict(count),success=count["complete"]+count["abstain"],
                correctness=pair("positive"),commands=pair("command"),linked=pair("linked"),multi=pair("multi"),
                inline=sum(len(x["inline"]) for x in rows),
                **{k:sum(x[k] for x in rows) for k in ("supported","unsupported","covered","used","slots")})

review={"regression":[],"holdout":[]}
for group in ("alder","nacre","peregrine","holdout"):
    rows=read("final/"+group+"/live.json")
    review["holdout" if group=="holdout" else "regression"].extend(annotate(group,r) for r in rows)
assert len(review["regression"])==45 and len(review["holdout"])==15
save("review.json",review)
report={k:summary(v) for k,v in review.items()}
report["baseline_holdout"]=[dict(id=r["id"],outcome={"q3":"refusal","q5":"partial","q7":"refusal","q8":"refusal"}.get(
    r["id"],"complete" if r["gold"] else "abstain"),command_ok=r["answer"]==r["facts"][0] if r["id"] in commands else None)
    for r in read("baseline/holdout/live.json")]
save("answer-summary.json",report)
print(report["regression"],report["holdout"])
