"""Aggregate frozen results. The claim-to-source annotations below are specific to this run."""
import hashlib
import json
import math
import re
from pathlib import Path
from statistics import mean
from collections import Counter
from xml.etree import ElementTree

out = Path(__file__).resolve().parent
root = out.parents[1]
def read(name):
    return json.loads((out/name).read_text(encoding="utf-8-sig"))

def save(name,data):
    (out/name).write_text(json.dumps(data,indent=2),encoding="utf8")

def quantiles(values):
    values=sorted(values)
    if not values:
        return None
    return [round(values[math.ceil(len(values)*p/100)-1],2) for p in (50,95,99)]

def timings(rows):
    data={"n":len(rows),"ms":quantiles(r["ms"] for r in rows)}
    for name in ["guard","search","rank","generation"]:
        pairs=[sum(c.get("stream_total_ms",c["ms"]) for c in r[name]) for r in rows if r.get(name)]
        data[name]=[len(pairs),quantiles(pairs)]
    for key in ["first_token_ms","first_useful_ms"]:
        values=[r[key] for r in rows if key in r]
        data[key]=[len(values),quantiles(values)]
    for key,items in [("guard_tokens",[call for r in rows for call in r.get("guard_calls",[])]),
                      ("answer_tokens",[r for r in rows if r.get("generation")])]:
        values=[r["usage"]["total_tokens"] for r in items if r.get("usage")]
        data[key]=[len(values),len(items),sum(values),quantiles(values)]
    return data

# Evidence snippets and card numbers reviewed against each returned answer and fixture.
claims={
    "a01":[(1,"37 hours")],"a02":[(1,"alderctl quarantine list --namespace atlas")],
    "a04":[(1,"driftGate to amber")],"a07":[(1,"Team Juniper"),(1,"violet-nine")],
    "a10":[(1,"fence=birch")],"a12":[(1,"revision R7"),(1,"maxUnavailable to 2 pods"),(1,"R7 supersedes R4")],
    "a14":[(1,"alderctl lease renew --scope basalt")],"a15":[(1,"quartz ledger"),(2,"Team Juniper")],
    "a19":[(2,"port 7337"),(1,"port 7447")],"a03":[(1,"73 seconds")],"a05":[(1,"cobalt digest")],
    "a06":[(1,"quartz ledger")],"a08":[(1,"7447")],"a09":[(1,"reed mode"),(1,"last verified image catalog")],
    "a11":[(1,"46 seconds")],"a16":[(2,"amber register"),(1,"harbor bucket")],"a18":[(1,"19 entries")],
    "follow-explicit":[(1,"amber register")],"follow-implicit":[(1,"83 minutes")],
    "h1":[(1,"29 days")],"h2":[(1,"nacrectl attest --zone plum")],"h4":[(1,"41 minutes")],
    "h6":[(1,"moss bucket")],"p01":[(1,"17 seconds")],"p03":[(2,"standard B8"),(2,"two witnesses")],
    "p05":[(1,"ochre spool")],"p06":[(1,"Rowan desk"),(1,"cedar six")],
    "p07":[(2,"/ready/quill"),(1,"umber ledger")],"p08":[(1,"17 seconds"),(2,"71 seconds")],
    "p12":[(1,"silver ledger")]
}
outcomes={"p05":"partial","h8":"wrong_reason","u03":"guard_error",
          **{i:"refusal" for i in ("p02","p04","h3","h5")}}
reviews=[]
all_rows=[]
groups={}
for cohort in ("alder","nacre","peregrine"):
    docs=read(cohort+"/fixture.json")["docs"]
    rows=read(cohort+"/live.json")
    all_rows.extend(rows)
    for r in rows:
        key=r["id"]
        group="stream" if r["route"].endswith("stream") else cohort
        groups.setdefault(group,[]).append(r)
        verdict=outcomes.get(key,"complete" if r["gold"] else "abstain")
        spans=[]
        refs=[int(i) for i in re.findall(r"\[(\d+)\]",r["answer"])]
        for card,phrase in claims.get(key,[]):
            source=r["sources"][card-1]
            assert phrase.casefold() in docs[source].casefold(),(key,phrase)
            assert card in refs or (key=="a14" and r["cited_source_ids"])
            spans.append({"card":card,"source":source,"support":phrase})
        assert bool(spans)==(verdict in ("complete","partial"))
        reviews.append(dict(group=group,id=key,outcome=verdict,answer=r["answer"],claims=spans,
            inline=refs,slots=len(r["sources"]),used=len(set(c["card"] for c in spans)),
            ambiguous_absence_citation=int(key=="p05"),answerable=bool(r["gold"])))
save("answer-review.json",reviews)
summary={}
for group in [*groups,"all"]:
    review=[r for r in reviews if r["group"]==group or group=="all"]
    substantive=[r for r in review if r["claims"]]
    summary[group]=dict(outcomes=dict(Counter(r["outcome"] for r in review)),
        claims=sum(len(r["claims"]) for r in substantive),inline=sum(len(r["inline"]) for r in substantive),
        used=sum(r["used"] for r in substantive),slots=sum(r["slots"] for r in substantive),
        timing=timings(groups.get(group,all_rows)))
summary["historical_schedule"]=timings(groups["alder"]+groups["stream"])
summary["live_load"]=[]
for batch in read("peregrine/live-load.json"):
    rows=batch["rows"]
    successful=sum(all(f.lower() in r["answer"].lower() for f in r["facts"]) for r in rows)
    summary["live_load"].append({**{k:v for k,v in batch.items() if k!="rows"},"successful":successful,
        "successful_rps":successful/batch["wall_s"],"timing":timings(rows)})
save("answers.json",summary)

def measure(rows):
    positives=[r for r in rows if r["gold"]]
    negatives=[r for r in rows if not r["gold"]]
    metrics=dict(positive=len(positives),negative=len(negatives),
                 empty_negative=sum(not r["final"] for r in negatives))
    for stage in ("raw","final"):
        for k in (1,3,5,10):
            values=[]
            for r in positives:
                gold=set(r["gold"])
                retrieved=r[stage][:k]
                gains=[int(n in gold and n not in retrieved[:i]) for i,n in enumerate(retrieved)]
                hits=sum(gains)
                dcg=sum(g/math.log2(i+2) for i,g in enumerate(gains))
                ideal=sum(1/math.log2(i+2) for i in range(min(k,len(gold))))
                values.append([hits/len(gold),hits/k,int(hits>0),
                    next((1/(i+1) for i,g in enumerate(gains) if g),0),dcg/ideal,hits/max(1,len(gains))])
            metrics[f"{stage}@{k}"]=[round(mean(col),5) for col in zip(*values)]
    for name,subset in [("multi",[r for r in positives if len(r["gold"])>1]),
                        ("hop",[r for r in positives if r["type"] in ("answerable_multi_hop","multi-hop")
                           or r["id"] in ("p04","p05","h3")])]:
        metrics[name]=[sum(set(r["gold"])<=set(r["final"]) for r in subset),len(subset)]
    metrics["misses"]={r["id"]:sorted(set(r["gold"])-set(r["final"])) if r["gold"] else r["final"]
          for r in rows if set(r["gold"])-set(r["final"]) or (not r["gold"] and r["final"])}
    return metrics

metrics={}
for cohort in ("alder","nacre","peregrine"):
    if not (out/cohort/"retrieval.json").exists():
        continue
    capture=read(cohort+"/retrieval.json")
    fixture=read(cohort+"/fixture.json")
    for case,row in zip(fixture["cases"],capture["rows"],strict=True):
        assert case["id"]==row["id"] and row["http"]==200
        row.update(gold=case["gold"],type=case.get("type",""))
        raw=" ".join(" ".join(capture["inputs"]["indexed"][s]) for s in row["gold"])
        assert all(f.casefold() in raw.casefold() for f in case["facts"]),case["id"]
    metrics[cohort]=measure(capture["rows"])
    metrics[cohort]["ms"]=capture["latency_ms"]
if (out/"seed.json").exists():
    for split in ("dev","test"):
        rows=[r for r in read("seed.json") if r["split"]==split]
        if not rows:
            continue
        metrics[split]=measure(rows)
        metrics[split]["loss"]=dict(Counter(v for r in rows for v in r["loss"].values()))
        metrics[split]["ms"]={stage:quantiles(sum(c["ms"] for c in r[stage]) for r in rows)
                                  for stage in ["search","rank"]}
save("retrieval-summary.json",metrics)
inputs=[p for folder in ("app","tests","ui",".github/workflows") for p in (root/folder).rglob("*")
        if p.is_file() and "__pycache__" not in p.parts]
inputs.extend(root/f for f in ("Dockerfile","requirements-prod.txt","requirements.txt"))
inputs.extend([out/"holdout.json",out/"protocol.md",out.parent/"independent_20261206/protocol.md",
               out.parent/"data/retrieval_golden_seed_v1.json"])
hashes={p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes().replace(b"\r\n",b"\n")).hexdigest()
        for p in inputs}
save("input-hashes.json",hashes)
