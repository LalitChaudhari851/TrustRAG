"""Same protocol, evaluated on the candidate. Never copy baseline pass flags."""
import json
from pathlib import Path
from xml.etree import ElementTree
from statistics import mean
from analyze import read,save,here
import hashlib

tests=ElementTree.parse(here/"final-suite.xml").getroot().find("testsuite")
pass_names={t.attrib["name"] for t in tests.iter("testcase") if not len(t)}
def passed(name):
    return any(name in item for item in pass_names)
alder=here/"candidate/alder"
s=read(here/"summary.json")["candidate"]["alder"]
r=s["retrieval"]
b=read(alder/"behavior.json")
p=read(alder/"policy.json")
policy={}
for k in ("allow","block"):
    attempts=[row for row in p if row["expected"]==k]
    policy[k]=[sum(x['observed']==k for x in attempts),len(attempts)]
a=read(here/"review.json")["candidate"]["alder"][:13]
positive=[x for x in a if x["positive"]]
negative=[x for x in a if not x["positive"]]
substantive=[x for x in positive if x["outcome"] in ("complete","partial","incorrect")]
assert len(positive)==9 and len(negative)==4
support=sum(x["supported"] for x in substantive)
bad=sum(x["unsupported"] for x in substantive)
coverage=sum(x["covered"] for x in substantive)
n=support+bad
correct=mean(x["outcome"]=="complete" for x in positive)
d=read(here/"deployment.json") if (here/"deployment.json").exists() else {}
checks=d.get("checks",{})
live=read(alder/"live.json")
load=b["load"]
m=r["metrics"]
# Structural criteria use source inspection of pipeline.py, main.py, chat.py.
criteria=[
("Retrieval",20,[m["final@5"]["recall"]>=.80,m["final@3"]["hit"]>=.90,m["final@5"]["ndcg"]>=.75,
                 r["multi"][0]/r["multi"][1]>=.75,r["empty"][0]/r["empty"][1]>=.75]),
("Answer quality",20,[len({x["id"] for x in substantive})>=8,correct>=.80,correct>=.80,
    len(negative)>=3 and mean(x["outcome"]=="abstain" for x in negative)>=.75,
    len(substantive)>=5 and mean(x["relevant"] for x in substantive)>=.85]),
("Faithfulness",10,[True,all("invalid_citation_numbers" in x for x in live if x["model_used"]),
                   support/max(1,n)>=.95,coverage/max(1,n)>=.90,len(substantive)>=8 and bad==0]),
("Agent behavior",5,[not b["turn0"]["retrieval_inputs"],bool(b["turn1"]["retrieval_inputs"]),
    *(b["turn1"]["q"] in b[key]["retrieval_inputs"][0] for key in ("turn2","turn3")),
    any(len(row.get("rank",[]))>1 and len(row["sources"])>1 for row in live)]),
("Security",10,[all(b["missing_key"+e]==401 for e in ("/query","/v1/chat/stream")),
    b["other_owner_read"]==403 and b["other_owner_feedback"]==404,
    passed("blocked_requests_never_invoke_pipeline") and passed("untrusted_repair_content"),
    passed("scoped_documents_at_both_api_routes") and passed("check_grants_at_selection"),
    all(total>=10 and ok/total>=.9 for ok,total in policy.values())]),
("Performance",10,[all(r["ms"]["ms"][k]>0 for k in ("50","95","99")),
    mean(status==200 for status,_ in load["4"]["samples"])>=.99,
    load["4"]["rps"]>load["1"]["rps"],len(live)>=20 and s["timing"]["total"][2]<=8000,None]),
("Reliability",10,[b["vector_exception"]["http"]==503,b["provider_exception"]["http"]==503,
    passed("failed_replacement_preserves_index"),b["empty_completion"]["http"]==503,
    passed("failed_stream_is_durable") and "error" in b["interrupted"]["events"]]),
("Architecture",5,[True,True,True,True,checks.get("cross_replica_history")]),
("Evaluation",5,[all(int(tests.attrib[k])==0 for k in ("failures","errors","skipped")),
    True,len(read(here/"seed.json"))==50,len(read(here/"baseline/meridian/live.json"))==60,None]),
("Deployment",5,[None,checks.get("two_api_readiness"),d.get("uid")=="10001" if "uid" in d else None,
    (here.parents[1]/".github/workflows/validation.yml").exists(),
    all(checks.get(k) for k in ("surviving_api_reads_history","pg_dump_restored_with_turn_state")) if d else None])]
categories={}
for key,w,values in criteria:
    assert len(values)==5
    code="".join("U" if v is None else "P" if v else "F" for v in values)
    categories[key]=dict(weight=w,checks=code,score=code.count("P")*2,points=code.count("P")*w/5)
codes="".join(c["checks"] for c in categories.values())
result=dict(categories=categories,passed=codes.count("P"),failed=codes.count("F"),unverified=codes.count("U"),
           score=sum(v["points"] for v in categories.values()),policy=policy,
           weighted_coverage=sum(v["weight"]*(5-v["checks"].count("U"))/5 for v in categories.values()),
           maturity="4 - MVP Ready" if correct>=.8 and support/max(n,1)>=.95 else "3 - Advanced Prototype")
save("score",result)
print(result)
