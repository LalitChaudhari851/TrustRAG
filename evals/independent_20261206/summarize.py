"""Summarize saved responses independently of the application metric implementations."""
import json
import statistics
from pathlib import Path
here=Path(__file__).resolve().parent
def read(p): return json.loads(p.read_text(encoding="utf-8-sig"))
fixture=read(here/"fixture.json")
data=read(here/"retrieval.json")
by_id={r["id"]:r for r in data["rows"]}
split_groups={}
failures=[]
for c in fixture["cases"]:
    row=by_id[c["id"]];final=row["final"];raw=row.get("raw",[])
    gold=set(c["gold"]); missing=gold-set(final)
    if gold:
        for group in {c["type"],"all","multi-source" if len(gold)>1 else "single-source"}:
            split_groups.setdefault(group,[]).append(len(gold&set(final))/len(gold))
    if row["http"]!=200 or missing or (not gold and final):
        reasons=[]
        if row["http"]!=200: reasons.append("API error")
        if missing-set(data["inputs"]["indexed"]): reasons.append("source absent after ingestion")
        if (missing&set(data["inputs"]["indexed"]))-set(raw): reasons.append("first-stage candidate miss")
        if missing&set(raw): reasons.append("candidate omitted by TinyBERT top-N/score gate")
        if not gold and final: reasons.append("related passages clear threshold despite missing requested fact")
        failures.append({"id":c["id"],"query":c["query"],"missing":sorted(missing),"raw_positions":{g:raw.index(g)+1 if g in raw else None for g in gold},
                         "returned":final,"diagnosis":reasons})
comp=[]
for split in ("dev","test"):
    previous=read(here.parent/"results/readiness_20261205"/(split+".json"))
    current=read(here/("replay-"+split+".json"))
    assert previous["dataset_sha256"]==current["dataset_sha256"]
    for m in ("recall@5","precision@5_fixed","mrr@5","ndcg@5"):
        def mean(d,arm):
            vals=[row[m] for row in d["variants"][arm]["queries"] if m in row]
            return statistics.mean(vals)
        a=mean(current,"passage");b=mean(current,"section_and_passage");arch=mean(previous,"section_and_passage")
        old=mean(previous,"passage")
        comp.append({"split":split,"metric":m,"original":a,"current":b,"difference":b-a,"relative_percent":100*(b-a)/a if a else None,
                     "prior_archived_current":arch,"prior_archived_baseline":old,"reproduces":abs(arch-b)<1e-6 and abs(old-a)<1e-6,
                     "n_answerable":sum(m in x for x in current["variants"]["passage"]["queries"])})
summary={"by_type_final_group_recall":{k:{"n":len(v),"recall":statistics.mean(v)} for k,v in split_groups.items()},
    "failures":failures,"historical_comparison":comp,
    "reference_facts_present_after_ingestion":{c["id"]:all(f.casefold() in " ".join(" ".join(data["inputs"]["indexed"].get(n,[])) for n in c["gold"]).casefold() for f in c["facts"]) for c in fixture["cases"] if c["gold"]}}
(here/"analysis.json").write_text(json.dumps(summary,indent=2),encoding="utf8")

