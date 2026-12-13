"""Inspect all 197 indexed chunks for previously missing evidence, without model scores."""
from pathlib import Path
import sys, re, json, hashlib
here=Path(__file__).resolve().parent
old=here.parent/"engineering_20261213"
sys.path.insert(0,str(old))
from index_review import passages
labels=json.loads((old/"hard-v2.json").read_text())
review={
 "seed_022":("insufficient",r"concurrency\s*policy|allow.{0,50}forbid|forbid.{0,50}replace",
             "Only Forbid examples. The complete list is not established."),
 "seed_023":("insufficient",r"starting\s*deadline|missed.{0,20}start",
             "No explanation of missed start semantics in the indexed snapshot. ActiveDeadlineSeconds is a different setting."),
 "seed_024":("insufficient",r"apache\s*bench|\bab\s+-|load.generator",
             "A BusyBox wget load generator is present. It does not establish an Apache Bench command."),
 "seed_028":("insufficient",r"\bperl\b|bigfloat|bpi\b|\bpi\b",
             "No Perl Pi job command found. Do not infer one from general Job examples."),
 "seed_037":("partial",r"concurrency\s*policy|maximum concurrent pods|pods that must successfully complete",
             "Job completions and parallelism are supported, but the interaction with the scheduling rule is unresolved."),
 "seed_038":("partial",r"apache\s*bench|\bab\s+-|targetcpuutilization|aiming to keep it around",
             "HPA target utilization is supported. No source demonstrates the requested Apache Bench workflow.")}
for r in labels:
    if r["id"] not in review:
        continue
    status,pattern,decision=review[r["id"]]
    hits={}
    for key,text in passages.items():
        text=" ".join(text.split())
        m=re.search(pattern,text,re.I)
        if m:
            hits[key]=text[max(0,m.start()-30):m.end()+58]
    r.update(status=status,scan_pattern=pattern,examples=hits,decision=decision)
    if status=="partial":
        prefixes=["035b47c7","81a4f786"] if r["id"]=="seed_037" else ["e073ea7e"]
        r["partial_evidence"]=[next(k for k in passages if k.startswith(p)) for p in prefixes]
    print(r["id"],len(hits))
payload={"chunks":len(passages),"digest":hashlib.sha256(json.dumps(passages,sort_keys=True).encode()).hexdigest(),
         "scope":"Reviewed only against available indexed text. Preserve original scoring and the v2 denominator.",
         "records":labels}
(here/"hard-v3.json").write_text(json.dumps(payload,indent=2))
