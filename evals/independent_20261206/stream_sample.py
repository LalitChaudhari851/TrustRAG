"""Secondary live latency and conversation observations, separate from the prespecified answer cohort."""
from run import *
from app.guardrails import single_call
from uuid import uuid4
schedule=[("a03",None),("a05",None),("a06",None),("a08",None),("a09",None),("a11",None),("a16",None),
          ("a18",None),("a14","follow"),("follow-explicit","follow"),("follow-implicit","follow")]
byid={c["id"]:c for c in CASES}
extra={"follow-explicit":"Where is it recorded?","follow-implicit":"And the expiry time?"}
with patch.object(main,"check_models_availability",return_value={"warnings":[]}),TestClient(main.app) as api:
    info=build()
    assert set(info["indexed"])==set(FIX["docs"])
    rows=[]
    original=single_call._call_guard_llm
    for id,thread in schedule:
        q=extra.get(id) or byid[id]["query"]; guard_calls=[]
        def meter(*args,**kwargs):
            response,ms=timed(original,*args,**kwargs)
            guard_calls.append({"ms":ms,"usage":getattr(response,"usage_metadata",None)})
            return response
        with patch.object(single_call,"_call_guard_llm",meter):
            resp,ms=timed(api.post,"/v1/chat/stream",json={"q":q,"thread_id":thread or str(uuid4())},headers=HEAD)
        ev=events(resp);done=next((d for n,d in ev if n=="done"),{})
        rows.append({"id":id,"query":q,"http":resp.status_code,"ms":ms,"done":done,
                     "guard_calls":guard_calls,"events":[n for n,_ in ev],"answer":"".join(d["delta"] for n,d in ev if n=="token"),
                     "sources":[d["source"] for n,v in ev if n=="sources" for d in v],
                     "error":next((d for n,d in ev if n=="error"),None)})
        save("live-stream",rows)
        if len(rows)>=3 and all(x["error"] or "temporarily unavailable" in x["answer"].lower() for x in rows[-3:]):break

