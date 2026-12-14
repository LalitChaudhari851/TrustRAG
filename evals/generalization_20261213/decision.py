"""Additional release checks. Offline evidence and the older rubric cannot authorize a release."""
import hashlib
from metrics import read, save, here

report=read(here/"quality.json")["candidate"]["atlas"]
run=read(here/"summary.json")["candidate"]["atlas"]
verification=read(here/"candidate.json")
for group in (verification,{(here/k).relative_to(here.parents[1]):v for k,v in read(here/"frozen.json").items()}):
    for rel,h in group.items():
        path=here.parents[1]/rel
        assert hashlib.sha256(path.read_bytes().replace(b"\r\n",b"\n")).hexdigest()==h,rel
checks={}
def at_least(name,pair,limit):
    n,d=pair
    checks[name]=dict(count=n,total=d,threshold=limit,passed=n/d>=limit if d else None)

for name,limit in (("task",.95),("correct",.95),("relevant",.95),("multi",.90),("joins",.90),("appropriate",.95)):
    at_least(name,report[name],limit)
at_least("strict_factual_support",(report["supported"],report["supported"]+report["unsupported"]),.99)
at_least("citation_accuracy",(report["valid"],report["valid"]+report["invalid"]),.99)
r=run["retrieval"]["metrics"]["final@5"]["recall"]
checks["recall"]={"measured":r,"threshold":.95,"passed":r>=.95}
ms=run["timing"]["total"][2]
checks["p95_ms"]={"measured":ms,"strict_upper_bound":5000,"passed":ms<5000}
for name in ("release-gate","deployment"):
    path=here/(name+".json")
    if path.exists():
        record=read(path)
        checks[name]=dict(passed=record["release_allowed"] if name=="release-gate" else
                          all(record["checks"].get(k) for k in ("two_api_readiness","cross_replica_history",
                            "surviving_api_reads_history","pg_dump_restored_with_turn_state")))
    else:
        checks[name]=dict(passed=None)
for name in ("external_security_review","customer_label_validation","provider_data_approval",
             "distributed_limit_drill","signed_promotion_rollback"):
    checks[name]=dict(passed=None)
from xml.etree import ElementTree
suite=ElementTree.parse(here/"final-suite.xml").getroot().find("testsuite")
acl=[t for t in suite.iter("testcase") if t.attrib["name"].startswith(("test_scoped_documents_at_both_api_routes",
     "test_check_grants_at_selection","test_trace_requires_deployment_opt_in"))]
checks["local_access"]={"tests":len(acl),"passed":len(acl)==6 and all(len(t)==0 for t in acl)}
save("decision",dict(checks=checks,failed=[k for k,v in checks.items() if v["passed"] is False],
    unknown=[k for k,v in checks.items() if v["passed"] is None],ready=all(v["passed"] is True for v in checks.values())))
print(read(here/"decision.json"))
