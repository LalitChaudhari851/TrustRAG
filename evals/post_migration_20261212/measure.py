"""Independent measurements, with temporary application state and forwarding-only live instrumentation."""
import argparse
import contextlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from contextvars import ContextVar
from pathlib import Path
import shutil
import sys
import time
from uuid import uuid4
from unittest.mock import patch

OUT = Path(__file__).resolve().parent
OLD = OUT.parent/"independent_20261206"
sys.path.insert(0, str(OLD))
os.environ.update(LOGFIRE_TOKEN="", LANGSMITH_API_KEY="", DOCUMENT_ACCESS_MODE="shared",
                  DOCUMENT_POLICY_FILE="", CHAT_DATABASE_URL="")
import run
import extended
import psutil
from app.guardrails import single_call

parser = argparse.ArgumentParser()
parser.add_argument("cohort", choices=["alder","nacre","peregrine","policy"])
parser.add_argument("mode", choices=["live","offline","policy"])
args = parser.parse_args()
folder = OUT/args.cohort
folder.mkdir(exist_ok=True)
fixture = {"alder": OLD/"fixture.json", "policy": OLD/"fixture.json",
           "nacre": OUT.parent/"remediation_20261206/heldout.json", "peregrine": OUT/"holdout.json"}[args.cohort]
shutil.copyfile(fixture, folder/"fixture.json")
run.HERE = folder
run.FIX = json.loads(fixture.read_text(encoding="utf8"))
run.CASES = run.FIX["cases"]
cases = {c["id"]:c for c in run.CASES}
current = ContextVar("request_measurement", default=None)
contexts = {}
process = psutil.Process()


async def observed_app(scope, receive, send):
    token = dict(scope.get("headers", [])).get(b"x-observation", b"").decode()
    row = contexts.get(token)
    if row is None:
        return await run.main.app(scope, receive, send)
    reset = current.set(row)
    async def observe(event):
        if event["type"] == "http.response.body":
            for part in event.get("body",b"").decode().split("\n\n"):
                if part.startswith("event: token\n"):
                    delta = json.loads(part.split("\ndata: ",1)[1])["delta"]
                    if delta:
                        wall = (time.perf_counter()-row["_start"])*1000
                        row.setdefault("first_token_ms",wall)
                        row["_visible"] += delta
                        if any(f.casefold() in row["_visible"].casefold() for f in row["facts"]):
                            row.setdefault("first_useful_ms",wall)
        await send(event)
    try:
        return await run.main.app(scope,receive,observe)
    finally:
        current.reset(reset)


def metered(name, fn):
    def call(*a,**kw):
        row=current.get()
        if row is None:
            return fn(*a,**kw)
        start=time.perf_counter()
        item={}
        row.setdefault(name,[]).append(item)
        try:
            value=fn(*a,**kw)
        except Exception as exc:
            item["error"]=type(exc).__name__
            raise
        finally:
            item["ms"]=(time.perf_counter()-start)*1000
        if name=="guard_calls":
            item["usage"]=getattr(value,"usage_metadata",None)
        if name=="search":
            item.update(query=a[0], sources=[x.get("source") for x in value])
        if name=="generation" and kw.get("stream"):
            def watch():
                try:
                    yield from value
                finally:
                    item["stream_total_ms"]=(time.perf_counter()-start)*1000
            return watch()
        return value
    return call


def request(api, c, stream=False, thread=None):
    key=uuid4().hex
    row=dict(id=c["id"], query=c["query"], facts=c["facts"], gold=c["gold"],
             route="/v1/chat/stream" if stream else "/query", _visible="", _start=time.perf_counter())
    contexts[key]=row
    payload={"q":c["query"], **({"thread_id":thread or key} if stream else {"return_trace":True})}
    try:
        r=api.post(row["route"],json=payload,headers={**run.HEAD,"x-observation":key,"x-eval-trace":"true"})
        row["ms"]=(time.perf_counter()-row["_start"])*1000
        row["http"]=r.status_code
        if stream and r.status_code==200:
            ev=run.events(r)
            row["events"]=[n for n,v in ev]
            row["error"]=next((v.get("code") for n,v in ev if n=="error"),None)
            data=next((v for n,v in ev if n=="done"),{})
            row["answer"]="".join(v["delta"] for n,v in ev if n=="token")
            cards=next((v for n,v in ev if n=="sources"),[])
        else:
            data=r.json()
            row["answer"]=data.get("answer") or ""
            cards=data.get("retrieval_trace",[])
        row.update(sources=[x["source"] for x in cards],**{k:data.get(k) for k in
            ("model_used","guard_model_used","status","cited_source_ids","invalid_citation_numbers","usage")})
    except Exception as exc:
        row.update(error=type(exc).__name__,ms=(time.perf_counter()-row["_start"])*1000,answer="",sources=[])
    finally:
        del contexts[key],row["_start"],row["_visible"]
    return row


def live(api):
    rows=[]
    with contextlib.ExitStack() as stack:
        for obj, attr, stage in [(run.main,"guard","guard"),(run.chat,"guard","guard"),
                (single_call,"_call_guard_llm","guard_calls"),(run.pipeline,"default_execute_chat","generation"),
                (run.chat,"execute_gateway_chat","generation"),(run.pipeline,"default_search","search"),
                (run.chat,"search_enterprise_knowledge","search"),(run.pipeline,"default_rerank","rank"),
                (run.chat,"rerank_documents","rank")]:
            stack.enter_context(patch.object(obj, attr, metered(stage,getattr(obj,attr))))
        schedule=[(cases[i],False,None) for i in run.FIX["live_ids"]]
        if args.cohort=="alder":
            schedule += [(cases[i],True,"follow" if i=="a14" else None) for i in
                ("a03","a05","a06","a08","a09","a11","a16","a18","a14")]
            schedule += [(dict(id=i,query=q,gold=["leases.html"],facts=[fact]),True,"follow")
                for i,q,fact in [("follow-explicit","Where is it recorded?","amber"),
                                 ("follow-implicit","And the expiry time?","83 minutes")]]
        for c,stream,thread in schedule:
            rows.append(request(api,c,stream,thread))
            run.save("live",rows)
        if args.cohort=="peregrine":
            load=[]
            for concurrency in (1,2):
                start=time.perf_counter()
                cpu=process.cpu_times()
                with ThreadPoolExecutor(concurrency) as pool:
                    samples=list(pool.map(lambda i: request(api,cases[i]),["p01","p03","p06","p12"]))
                after=process.cpu_times()
                load.append(dict(concurrency=concurrency,wall_s=time.perf_counter()-start,
                                 cpu_s=after.user+after.system-cpu.user-cpu.system,
                                 rss_mib_after=process.memory_info().rss/2**20,rows=samples))
                run.save("live-load",load)


with run.TestClient(observed_app) as api:
    if args.mode=="policy":
        extended.policy(api)
    else:
        info=run.build()
        assert set(info["indexed"])==set(run.FIX["docs"])
        if args.mode=="live":
            live(api)
        else:
            run.offline(api,info)
            if args.cohort=="alder":
                extended.load_test(api)
