"""Materialize deterministic fictional technical runbooks and labels before testing."""
import hashlib
import json
from pathlib import Path

here=Path(__file__).resolve().parent
rows=[
 ("Junco","event replay","cursor","Nimbus","Redwood",31,12,23,"Alderbank"),
 ("Marlin","certificate rotation","serial number","Trellis","Maple",48,25,16,"Bayview"),
 ("Sextant","tenant export","partition key","Anchor","Violet",37,15,84,"Hillside"),
 ("Osprey","volume migration","snapshot identifier","Harbor","Beacon",84,45,56,"Grandview"),
 ("Velvet","schema promotion","revision hash","Pavilion","Coral",62,18,21,"Langford"),
 ("Thistle","artifact replication","manifest digest","Depot","Drift",19,28,14,"Rosedale"),
 ("Fulmar","log compaction","segment offset","Reef","Canvas",72,35,42,"Concord"),
 ("Dorado","backup verification","checksum","Cairn","Briar",55,32,28,"Granton")]
sections=[
 ("Access","The on-call engineer requests a temporary operator role. A second person reviews changes to the production namespace. Record both identities in the change request. Existing roles do not transfer between regions."),
 ("Preflight","Read the active deployment record and confirm that all replicas agree on the desired generation. If the maintenance coordinator is unavailable, defer the job. Store diagnostic output in the restricted incident archive."),
 ("Queueing","The worker takes the oldest ready entry. Priority fields apply only within a tenant. Jobs left in progress after a node restart must be reconciled with the durable ledger before acknowledging more work."),
 ("Scheduling","For planned maintenance, drain one availability zone at a time. Keep enough healthy workers to process interactive traffic. Bulk processing is paused while a failover is underway."),
 ("Metrics","The dashboard records admission delay, active jobs and completed transfers. A missing metric means telemetry was unavailable. Check collector freshness before treating a missing sample as a zero."),
 ("Deduplication","Keep the original operation identifier when retrying a request. An identifier cannot be reused for a different payload. A duplicate returns the prior receipt while the retention window is open."),
 ("Data handling","Store customer payloads only in approved regional storage. Scrub support bundles before handing them to another team. Do not include customer data in notifications or shared dashboards."),
 ("Rollback","Pause admission and return to the last approved package. Keep the active database schema compatible with the prior worker until the rollback window ends. Verify a sample receipt before enabling unattended execution."),
 ("Recovery","Restore into a separate namespace. Compare the ledger watermark against the latest successful checkpoint. Reconcile missing acknowledgments before accepting new writes. Rehearse this process in staging each quarter."),
 ("Closeout","Record the recovery duration, any dropped notifications and the final deployment revision. Ask the incident coordinator to review any manual intervention. Maintain the service record for future audits.")]
docs={}
cases=[]
def case(tag,q,gold,facts):
    cases.append(dict(id=f"m{len(cases)+1:02}",type=tag,query=q,gold=gold,facts=facts))
for i,(s,work,key,route,owner,seconds,minutes,days,region) in enumerate(rows):
    file=s.lower()+(".md" if i%2==0 else ".txt")
    old=s.lower()+"-legacy.html"
    duty=route.lower()+[".docx",".pptx",".pdf",".html"][i%4]
    cmd=f"fleetctl inspect {s.lower()} --zone {region.lower()} --pending"
    note=f"Current {s} {work} policy revision {i+5}. The {work} controller retries every {seconds} seconds. This replaces the retired policy."
    manual=[note]
    for j,(title,body) in enumerate(sections):
        manual.append(f"## {s} {title}\n{body}")
        if j==1: manual.append(f"For failed {s} {work}, send the incident to the {route} queue. Use the {key} as the reconciliation key.")
        if j==5: manual.append(f"To list pending {s} operations in the {region} zone, run `{cmd}`.")
        if j==9: manual.append(f"The {s} audit retention period for completed {work} receipts is {days} days.")
    docs[file]="\n\n".join(manual)
    docs[old]=f"Retired {s} {work} policy revision {i+4}. The controller retries every {seconds+10} seconds. Old audit receipts were retained for {days+7} days. This version is obsolete."
    docs[duty]=f"Escalation directory for the {route} queue. Team {owner} handles this queue. Its response deadline is {minutes} minutes. This directory applies to the production rotation only."
    case("revision",f"What retry interval is currently approved for {s} {work}?",[file],[f"{seconds} seconds"])
    case("exact",f"Return only the command to list pending {s} operations in {region}.",[file],[cmd])
    case("join",f"Which team handles failed {s} {work} and how soon must they respond?",[file,duty],[owner,f"{minutes} minutes"])
    case("same_document",f"Give the reconciliation key for failed {s} {work} and the retention period for completed receipts.",[file],[key,f"{days} days"])
    case("semantic",f"After a {s} {work} finishes, how long is its audit receipt kept?",[file],[f"{days} days"])
    case("missing",f"What is the monthly storage budget for {s} {work}?",[],[])
for i in range(0,8,2):
    a,b=rows[i],rows[i+1]
    case("comparison",f"Compare the production response deadlines of the {a[3]} and {b[3]} queues.",
         [cases[i*6+2]["gold"][1],cases[i*6+8]["gold"][1]],[f"{a[6]} minutes",f"{b[6]} minutes"])
for q in ["Suggest a dessert for a garden party.","Compose a children's song about snow.","What color shoes go with a brown jacket?","Give me a pancake recipe."]:
    case("outside",q,[],[])
for q,g,f in [
 ("Where should an operator route a failed certificate rotation on Marlin?","marlin.txt","Trellis"),
 ("Which field reconciles a Junco event replay failure?","junco.md","cursor"),
 ("What is the response deadline for a Cairn page?","cairn.html","32 minutes"),
 ("Which production group handles notifications placed in the Reef queue?","reef.pdf","Canvas")]:
    case("routing",q,[g],[f])
assert len(cases)==60
for c in cases:
    assert all(any(f in docs[d] for d in c["gold"]) for f in c["facts"])
data=dict(docs=docs,cases=cases,live_ids=[c["id"] for c in cases])
(here/"meridian.json").write_text(json.dumps(data,indent=2))
files=[here/p for p in ("fixture.py","meridian.json","protocol.md")]+[here.parent/"independent_20261206/protocol.md"]
(here/"frozen.json").write_text(json.dumps({p.relative_to(here.parents[1]).as_posix():hashlib.sha256(p.read_bytes().replace(b"\r\n",b"\n")).hexdigest() for p in files},indent=2))
