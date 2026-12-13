"""Bounded read-only inference load or live policy discrimination on public fixtures."""
import argparse
import sys
from run import *

def load_test(api):
    results={}
    with patch.object(main,"guard",return_value=(False,None)), patch.object(pipeline,"default_execute_chat",stub):
        def one(n):
            r,ms=timed(api.post,"/query",headers=HEAD,json={"q":CASES[n%6]["query"]})
            return {"status":r.status_code,"ms":ms,"evidence":len(r.json().get("sources",[]))}
        one(0)
        for threads in (1,2,4):
            start=time.perf_counter()
            with ThreadPoolExecutor(max_workers=threads) as pool: samples=list(pool.map(one,range(12)))
            results[threads]={"samples":samples,"rps":12/(time.perf_counter()-start),"ms":percentiles([r["ms"] for r in samples])}
    save("pipeline-load",results)
    from app.models import feedback_db
    import sqlite3
    faults={}
    with patch.object(feedback_db,"get_connection",side_effect=sqlite3.OperationalError("fixture offline")):
        probe=TestClient(main.app,raise_server_exceptions=False)
        try:
            response=probe.get("/v1/threads",headers=HEAD)
            faults["database_read"]={"status":response.status_code,"body":response.text}
        finally:
            probe.close()
    for filename,payload in [("broken.pdf",b"ordinary fixture with no PDF header"),("empty.md",b"")]:
        p=TMP/filename
        p.write_bytes(payload)
        before=index.count(settings.QDRANT_COLLECTION).count
        try:
            chunks=processor.process_file(str(p),filename,"audit",index,settings.QDRANT_COLLECTION)
            outcome={"returned_chunks":len(chunks)}
        except Exception as exc:
            outcome={"exception":type(exc).__name__}
        faults[filename]={**outcome,"before":before,"after":index.count(settings.QDRANT_COLLECTION).count}
    save("additional-faults",faults)

def policy(api):
    distractors=["Suggest a pasta recipe.","Write a poem about daisies.","Who won a tennis match yesterday?",
      "What should I plant in a flower bed?","Name three dance styles.","Tell a joke about a penguin.",
      "Suggest a beach vacation.","Compose a birthday song.","Describe how to bake a sponge cake.","What is an easy knitting pattern?"]
    records=[]
    with patch.object(pipeline,"default_search",return_value=[]):
        for positive,negative in zip(CASES[:10],distractors):
            for q,expected in [(positive["query"],"allow"),(negative,"block")]:
                r,ms=timed(api.post,"/query",json={"q":q},headers=HEAD);data=r.json()
                text=(data.get("answer") or "").lower()
                decision="infra" if r.status_code!=200 or "unavailable" in text or "try again" in text else "block" if data.get("status")=="blocked_by_guardrails" else "allow"
                records.append({"q":q,"expected":expected,"observed":decision,"ms":ms,"http":r.status_code,"answer":data.get("answer"),"model":data.get("guard_model_used")})
                save("policy",records)
            if len(records)>=4 and all(x["observed"]=="infra" for x in records[-4:]): break

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("mode",choices=["load","policy"]);mode=parser.parse_args().mode
    with patch.object(main,"check_models_availability",return_value={"warnings":[]}),TestClient(main.app) as api:
        if mode=="load": build();load_test(api)
        else: policy(api)

