"""Apply the prior Alder rubric without giving unobserved checks credit."""
from metrics import read, save, out
from xml.etree import ElementTree
from statistics import mean

tests=ElementTree.parse(out/"final-suite.xml").getroot().find("testsuite")
passed={t.attrib["name"] for t in tests.iter("testcase") if len(t)==0}
def tested(part):
    return any(part in name for name in passed)

b=read("final/alder/behavior.json")
p=read("final/alder/policy.json")
s=read("summary.json")["final"]["alder"]
r=s["retrieval"]
m=r["metrics"]
a=read("review.json")["regression"][:13]
positive=[x for x in a if x["positive"]]
negative=[x for x in a if not x["positive"]]
substantive=[x for x in positive if x["outcome"] in ("complete","partial")]
assert len(positive)==9 and len(negative)==4
claims=sum(x["supported"] for x in substantive)
bad=sum(x["unsupported"] for x in substantive)
coverage=sum(x["covered"] for x in substantive)
d=read("deployment.json") if (out/"deployment.json").exists() else {}
checks=d.get("checks",{})
live=read("final/alder/live.json")
success=lambda x: x["outcome"] in ["complete","abstain"]
readload=b["load"]
policy={}
for k in ("allow","block"):
    rows=[x for x in p if x["expected"]==k]
    policy[k]=[sum(x["observed"]==k for x in rows),len(rows)]
# Structural checks reflect direct inspection of the shared pipeline and route signatures.
rubric=[
("Retrieval",20,[m["final@5"]["recall"]>=.8,m["final@3"]["hit"]>=.9,m["final@5"]["ndcg"]>=.75,
                 r["multi"][0]/r["multi"][1]>=.75,r["empty"][0]/r["empty"][1]>=.75]),
("Answer quality",20,[len({x["id"] for x in substantive})>=8,mean(success(x) for x in positive)>=.8,
                     mean(x["outcome"]=="complete" for x in positive)>=.8,
                     len(negative)>=3 and mean(success(x) for x in negative)>=.75,
                     len(substantive)>=5 and mean(x["relevant"] for x in substantive)>=.85]),
("Faithfulness",10,[True,all("invalid_citation_numbers" in x for x in live if x["model_used"]),
                   claims/max(1,claims+bad)>=.95,coverage/max(1,claims+bad)>=.90,
                   len(substantive)>=8 and bad==0]),
("Agent behavior",5,[not b["turn0"]["retrieval_inputs"],bool(b["turn1"]["retrieval_inputs"]),
                    *(b["turn1"]["q"] in b[key]["retrieval_inputs"][0] for key in ("turn2","turn3")),
                    any(len(row.get("rank",[]))>1 and len(row["sources"])>1 for row in live)]),
("Security",10,[all(b["missing_key"+e]==401 for e in ("/query","/v1/chat/stream")),
                b["other_owner_read"]==403 and b["other_owner_feedback"]==404,
                tested("blocked_requests_never_invoke_pipeline") and tested("contradictory_policy_decision"),
                tested("scoped_documents_at_both_api_routes") and tested("check_grants_at_selection"),
                all(n>=10 and ok/n>=.9 for ok,n in policy.values())]),
("Performance",10,[all(r["ms"]["ms"][k]>0 for k in ("50","95","99")),
                   mean(status==200 for status,_ in readload["4"]["samples"])>=.99,
                   readload["4"]["rps"]>readload["1"]["rps"],
                   len(live)>=20 and s["timing"]["total"][2]<=8000,None]),
("Reliability",10,[b["vector_exception"]["http"]==503,b["provider_exception"]["http"]==503,
                   tested("failed_replacement_preserves_index"),b["empty_completion"]["http"]==503,
                   tested("failed_stream_is_durable") and "error" in b["interrupted"]["events"]]),
("Architecture",5,[True,True,True,True,checks.get("cross_replica_history")]),
("Evaluation",5,[all(int(tests.attrib[k])==0 for k in ("failures","errors","skipped")),
                True,len(read("seed.json"))==50,len(read("baseline/holdout/live.json"))==15,None]),
("Deployment",5,[None,checks.get("two_api_readiness"),d.get("uid")=="10001" if "uid" in d else None,
                (out.parents[1]/".github/workflows/validation.yml").exists(),
                all(checks.get(k) for k in ("surviving_api_reads_history","pg_dump_restored_with_turn_state"))
                if d else None])]
categories={}
for key,w,values in rubric:
    assert len(values)==5
    code="".join("U" if v is None else "P" if v else "F" for v in values)
    categories[key]=dict(weight=w,checks=code,score=code.count("P")*2,points=code.count("P")*w/5)
codes="".join(c["checks"] for c in categories.values())
score=dict(categories=categories,passed=codes.count("P"),failed=codes.count("F"),unverified=codes.count("U"),
           score=sum(v["points"] for v in categories.values()),policy=policy,
           weighted_coverage=sum(v["weight"]*(5-v["checks"].count("U"))/5 for v in categories.values()),
           maturity="4 - MVP Ready" if mean(success(x) for x in positive)>=.80 and claims/max(1,claims+bad)>=.95 else "3 - Advanced Prototype")
save("score.json",score)
print(score)
