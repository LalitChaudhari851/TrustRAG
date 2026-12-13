"""Apply the original acceptance checks in order to the reviewed December run."""
import json
from pathlib import Path
from xml.etree import ElementTree

out = Path(__file__).resolve().parent
def read(name):
    return json.loads((out/name).read_text(encoding="utf-8-sig"))

tests = ElementTree.parse(out/"final-suite.xml").getroot().find("testsuite")
assert [int(tests.attrib[k]) for k in ("tests","failures","errors","skipped")]==[212,0,0,0]
raw=read("answers.json")
assert raw["alder"]["outcomes"]=={"complete":9,"abstain":3,"guard_error":1}
assert raw["stream"]["outcomes"]=={"complete":11}
assert raw["historical_schedule"]["ms"][1]<=8000
retrieval=read("retrieval-summary.json")["alder"]
assert retrieval["final@5"][0]==retrieval["final@3"][2]==retrieval["final@5"][4]==1
assert retrieval["multi"]==[6,6] and retrieval["empty_negative"]==3
policy=read("policy/policy.json")
assert len(policy)==20 and all(r["expected"]==r["observed"] for r in policy)
behavior=read("alder/behavior.json")
assert behavior["other_owner_read"]==403 and behavior["other_owner_feedback"]==404
assert all(behavior["missing_key"+route]==401 for route in ("/query","/v1/chat/stream"))
assert all(behavior[k]["http"]==503 for k in ("vector_exception","provider_exception","empty_completion"))
assert behavior["load"]["4"]["rps"]>behavior["load"]["1"]["rps"]
assert sum(v==200 for v,_ in behavior["load"]["4"]["samples"])==80
assert len(read("alder/live.json")[8]["search"])==2
assert all(read("deployment.json")["checks"].get(k) for k in (
    "production_dockerfile_built","two_api_readiness","cross_replica_history",
    "surviving_api_reads_history","pg_dump_restored_with_turn_state"))
assert read("deployment.json")["uid"]=="10001"
hashes=read("input-hashes.json")
assert all(hashes[k]==v for k,v in read("image-inventory.json")["sources"].items())
assert hashes["evals/independent_20261206/protocol.md"]==read("../remediation_20261206/scorecard.json")["protocol_sha256_normalized"]
rubric=[
    ("Retrieval",20,"PPPPF"), ("Answer quality",20,"PPPPP"),
    ("Faithfulness",10,"PPPPP"), ("Agent behavior",5,"PPPPP"),
    ("Security",10,"PPPPP"), ("Performance",10,"PPPPU"),
    ("Reliability",10,"PPPPP"), ("Architecture",5,"PPPPP"),
    ("Evaluation",5,"PPPPU"), ("Deployment",5,"UPPPP")]
categories={name:dict(weight=w,checks=code,score=code.count("P")*2,points=code.count("P")*w/5)
            for name,w,code in rubric}
codes="".join(code for name,w,code in rubric)
result=dict(categories=categories,passed=codes.count("P"),failed=codes.count("F"),
            unverified=codes.count("U"),weighted_coverage=sum((5-code.count("U"))*w/5 for name,w,code in rubric),
            score=sum(v["points"] for v in categories.values()),maturity="4 - MVP Ready")
(out/"score.json").write_text(json.dumps(result,indent=2))
print(result["score"],result["passed"],result["weighted_coverage"])
