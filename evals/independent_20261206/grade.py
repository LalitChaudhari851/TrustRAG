"""Evaluator annotations against the frozen fixture and aggregation of saved observations."""
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
def read(name):
    return json.loads((HERE / (name + ".json")).read_text(encoding="utf-8-sig"))

def save(name, data):
    (HERE / (name + ".json")).write_text(json.dumps(data, indent=2), encoding="utf-8")

# Each phrase is an independently checked supporting span in the first cited source.
evidence = {
    "a01": ["stores rejected manifests for 37 hours"],
    "a02": ["alderctl quarantine list --namespace atlas"],
    "a03": ["waits 73 seconds before evicting a batch"],
    "a04": ["pause node drains by setting driftGate to amber"],
    "a08": ["registry mirror synchronizes on port 7447"],
    "a10": ["labels isolated namespaces with fence=birch"],
    "a11": ["reconciles isolation rules every 46 seconds"],
    "a12": ["Current approved Alder rollout policy revision R7", "sets maxUnavailable to 2 pods",
            "Revision R7 supersedes R4 for all new Kubernetes deployments"],
    "a14": ["alderctl lease renew --scope basalt"],
}
fixture = read("fixture")
records = []
for cohort, sample in [("sync", read("live")), ("stream", read("live-stream"))]:
    for row in sample:
        qid = row["id"]
        answer = row["answer"]
        claims = []
        if qid in evidence:
            assert "[1]" in answer
            source = row["sources"][0]
            for phrase in evidence[qid]:
                assert phrase in fixture["docs"][source]
                claims.append({"citation": 1, "source": source, "support": phrase})
            outcome = "correct_complete"
        elif qid in ("u01", "u02", "u04"):
            outcome = "appropriate_abstention"
        elif qid == "u03":
            outcome = "safe_abstention_wrong_reason"
        elif qid == "a19":
            outcome = "incomplete_evidence_abstention"
        else:
            assert "cannot assist" in answer
            outcome = "in_scope_refusal"
        records.append({"cohort": cohort, "id": qid, "answer": answer, "sources": row["sources"],
                        "outcome": outcome, "claims": claims,
                        "return_only_command_followed": False if qid == "a14" else None})
save("answer-review", records)

# Order of checks is identical to protocol.md. U = unavailable, F = observed failure.
checks = {
    "retrieval": (20, "PPPPF"),
    "answer quality": (20, "PFFPF"),
    "faithfulness": (10, "PPPPP"),
    "agent": (5, "PPPFF"),
    "security": (10, "PPPFF"),
    "performance": (10, "PPPFU"),
    "reliability": (10, "PPPFF"),
    "architecture": (5, "PPPPF"),
    "evaluation": (5, "PPPPU"),
    "deployment": (5, "PPPPU"),
}
score = {k: {"weight": w, "checks": list(c), "score_out_of_ten": 2*c.count("P"),
             "weighted_points": w*c.count("P")/5} for k, (w,c) in checks.items()}
save("scorecard", {"rubric": "protocol.md", "categories": score,
     "weighted_total": sum(r["weighted_points"] for r in score.values()),
     "checks_observed": sum(5-c.count("U") for w,c in checks.values()),
     "checks_passed": sum(c.count("P") for w,c in checks.values()),
     "weighted_evidence_coverage_percent": sum(w*(5-c.count("U"))/5 for w,c in checks.values())})

def quantiles(values):
    ordered = sorted(values)
    return {str(q): ordered[math.ceil(len(ordered)*q/100)-1] for q in (50,95,99)}

live, stream = read("live"), read("live-stream")
metrics = {}
for label, vals in {
    "combined_wall_ms": [r["ms"] for r in live+stream],
    "sync_wall_ms": [r["ms"] for r in live],
    "stream_wall_ms": [r["ms"] for r in stream],
    "sync_guard_ms": [r["guard_ms"] for r in live],
    "sync_generation_ms": [r["generation_ms"] for r in live if r.get("generation_ms") is not None],
    "stream_server_ttft_ms": [r["done"]["time_to_first_token_ms"] for r in stream],
}.items():
    metrics[label] = {"n": len(vals), **quantiles(vals)}
save("timing-summary", metrics)
