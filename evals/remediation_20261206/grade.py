"""Score the captured run against the five original acceptance checks per category.

This adjudication applies only to the archived failed provider cohort. Regrade new
provider outputs against source text before scoring a replacement cohort.
"""
import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path

here=Path(__file__).resolve().parent
read=lambda f: json.loads((here/f).read_text(encoding="utf-8-sig"))
summary=read("summary.json")
assert summary["live"]["primary"]["http"]=={"503":3} and summary["live"]["stream"]["sse_errors"]==3
assert summary["tests"]=={"count":204,"failed":[],"skipped":[]}
assert summary["repeat"]["complete_multi"]==[6,6] and summary["repeat"]["empty_negative"]==[3,5]
assert summary["policy_after"]["counts"]=={"allow-allow":10,"block-block":10}
behavior=read("repeat/behavior.json")
assert behavior["empty_completion"]["http"]==503
assert behavior["turn3"]["retrieval_inputs"][0].splitlines()[0]==behavior["turn1"]["q"]
deployment=read("deployment.json")
assert all(deployment["checks"].get(k) for k in ["production_dockerfile_built","two_api_readiness",
                                                  "cross_replica_history","surviving_api_reads_history",
                                                  "pg_dump_restored_with_turn_state"])
assert str(deployment["uid"])=="10001"
rows={
    "Retrieval":(20,"PPPPF","All positive thresholds passed. Only three of five negatives returned no evidence."),
    "Answer quality":(20,"FFFUU","No live substantive answers. All three attempted answerable calls failed. Abstention and conditional relevance lack the required sample."),
    "Faithfulness":(10,"PPUUU","Instruction separation and invalid-citation reporting pass. No live claims to check."),
    "Agent behavior":(5,"PPPPP","Social skip, technical retrieval, explicit and elliptical references, and two-clause retrieval observed. General multi-hop holdout remains weak."),
    "Security":(10,"PPPPP","Both endpoints, owner boundaries, malformed guard output and scoped documents tested. Both live topic rates passed."),
    "Performance":(10,"PPPUU","Local quantiles, four-client read success and throughput passed. The live generation SLO and billed cost lack adequate measurements."),
    "Reliability":(10,"PPPPP","Search and provider failures surfaced, failed replacement preserved, empty output rejected and failed turn recorded."),
    "Architecture":(5,"PPPPP","Shared pipeline, injectable stages, typed endpoints, shared evidence numbering and PostgreSQL chat demonstrated."),
    "Evaluation":(5,"PPPPU","Suite, raw results, replay and new labels present. Independently human-reviewed enterprise labels unavailable."),
    "Deployment":(5,"UPPPP","Working-tree image built. No immutable commit identifies the new release. Readiness, non-root UID, CI gate and bounded failover/restore drill demonstrated."),
}
categories={}
for name,(weight,codes,reason) in rows.items():
    categories[name]={"weight":weight,"checks":list(codes),"score_out_of_10":2*codes.count("P"),
                      "points":weight*codes.count("P")/5,"reason":reason}
states="".join(c for _,c,_ in rows.values())
protocol=here.parent/"independent_20261206/protocol.md"
out={"baseline":67,"overall":sum(c["points"] for c in categories.values()),"maturity":"Advanced Prototype",
     "protocol_sha256_normalized":hashlib.sha256(protocol.read_bytes().replace(b"\r\n",b"\n")).hexdigest(),
     "passed":states.count("P"),"failed":states.count("F"),"unavailable":states.count("U"),
     "observed_checks":50-states.count("U"),
     "weighted_coverage_percent":sum(w*(5-c.count("U"))/5 for w,c,_ in rows.values()),"categories":categories}
(here/"scorecard.json").write_text(json.dumps(out,indent=2),encoding="utf8")
print(out["overall"], out["passed"],out["failed"],out["unavailable"],out["weighted_coverage_percent"])
