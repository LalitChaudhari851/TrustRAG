"""Run from the repository root. All writable application state is in a new scratch directory."""
import argparse
import hashlib
import json
import math
import os
import statistics
import sys
import tempfile
import textwrap
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace as Obj
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
FIX = json.loads((HERE / "fixture.json").read_text(encoding="utf8"))
CASES = FIX["cases"]
CACHE = ROOT / "scratch/readiness-ir"
TMP = Path(tempfile.mkdtemp(prefix="evaluation-", dir=ROOT / "scratch"))
os.environ.update(
    QDRANT_CLUSTER_ENDPOINT=":memory:", QDRANT_COLLECTION="fictional_alder",
    AUTH_MODE="apikey", API_KEYS="fixture-one,fixture-two", EMBEDDING_BACKEND="local",
    DENSE_EMBEDDING_MODEL=str(CACHE / "container-model"), HF_HUB_OFFLINE="1",
    BM25_MODEL_PATH=str(next((CACHE/"bm25/models--Qdrant--bm25/snapshots").iterdir())),
    FLASHRANK_CACHE_DIR=str(CACHE/"ranker-cache"), HYBRID_SEARCH="true",
    RERANKER_MIN_SCORE="0.08", RERANKER_RELATIVE_MARGIN="0.20", RETRIEVAL_MODE="tinybert",
    QUERY_REWRITE="followup_only", GUARD_MODE="single_call", LANGSMITH_TRACING="false",
    LOGFIRE_SEND_TO_LOGFIRE="false", SQLITE_DB_PATH=str(TMP/"checkpoints.db"),
    FEEDBACK_DB_PATH=str(TMP/"threads.db"), DATABASE_URL="", OMP_NUM_THREADS="2",
    MKL_NUM_THREADS="2", TOKENIZERS_PARALLELISM="false",
)
os.chdir(TMP)
from fastapi.testclient import TestClient
from app import main
from app.agents import pipeline
from app.api.routes import chat
from app.ingestion import processor
from app.services.retrieval.qdrant_service import client as index, search_enterprise_knowledge
from app.services.retrieval.ranking_service import rerank_documents
from app.config import settings

HEAD = {"X-API-Key": "fixture-one"}
def save(name, data):
    (HERE/(name+".json")).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf8")

def pdf(path, text):
    from pypdf import PdfWriter
    from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
    w=PdfWriter()
    page=w.add_blank_page(650,800)
    font=DictionaryObject({NameObject("/Type"):NameObject("/Font"),NameObject("/Subtype"):NameObject("/Type1"),NameObject("/BaseFont"):NameObject("/Helvetica")})
    page[NameObject("/Resources")]=DictionaryObject({NameObject("/Font"):DictionaryObject({NameObject("/F1"):font})})
    stream=DecodedStreamObject()
    lines=["BT /F1 11 Tf 40 740 Td 14 TL"]+["("+line+") Tj T*" for line in textwrap.wrap(text,85)]+["ET"]
    stream.set_data("\n".join(lines).encode("ascii"))
    page[NameObject("/Contents")]=w._add_object(stream)
    w.write(path)

def build():
    from docx import Document
    from pptx import Presentation
    from pptx.util import Inches
    root=TMP/"manuals"
    root.mkdir()
    for name,body in FIX["docs"].items():
        path=root/name
        if path.suffix==".docx":
            doc=Document(); doc.add_paragraph(body); doc.save(path)
        elif path.suffix==".pptx":
            deck=Presentation(); slide=deck.slides.add_slide(deck.slide_layouts[6])
            slide.shapes.add_textbox(Inches(1),Inches(1),Inches(8),Inches(4)).text_frame.text=body
            deck.save(path)
        elif path.suffix==".pdf":
            pdf(path,body)
        elif path.suffix==".html":
            path.write_text("<html><body><main><p>"+body+"</p></main></body></html>",encoding="utf8")
        else:
            path.write_text(body,encoding="utf8")
    processor.ensure_collection_exists(index,settings.QDRANT_COLLECTION)
    processor.process_directory(str(root),"audit",index,settings.QDRANT_COLLECTION)
    rows=index.scroll(settings.QDRANT_COLLECTION,limit=500,with_payload=True)[0]
    by_source={}
    for point in rows:
        by_source.setdefault(point.payload["source"],[]).append(point.payload["text"])
    for case in CASES:
        raw=" ".join(FIX["docs"][name] for name in case["gold"]).casefold()
        assert all(fact.casefold() in raw for fact in case["facts"]),case["id"]
    return {"indexed":by_source,"count":len(rows),"missing_sources":sorted(set(FIX["docs"])-by_source.keys())}

def percentiles(values):
    if not values: return {}
    x=sorted(values)
    return {str(q):round(x[math.ceil(q*len(x)/100)-1],2) for q in (50,95,99)}

def metrics(order,gold,k):
    g=set(gold); seq=order[:k]
    if not g: return {}
    seen=set(); gains=[]
    for item in seq:
        gains.append(int(item in g and item not in seen))
        seen.add(item)
    hits=sum(gains)
    dcg=sum(v/math.log2(i+2) for i,v in enumerate(gains))
    return {"recall":hits/len(g),"precision_fixed":hits/k,"precision_returned":hits/max(1,len(seq)),
            "hit":int(hits>0),"all":int(hits==len(g)),"rr":next((1/(i+1) for i,v in enumerate(gains) if v),0),
            "ndcg":dcg/sum(1/math.log2(i+2) for i in range(min(k,len(g))))}

def timed(fn,*args,**kwargs):
    t=time.perf_counter(); value=fn(*args,**kwargs); return value,round((time.perf_counter()-t)*1000,2)

def events(response):
    return [(rows[0][7:],json.loads(rows[1][6:])) for part in response.text.strip().split("\n\n") if (rows:=part.splitlines()) and len(rows)>=2]

def stub(*args,stream=False,**kwargs):
    if stream: return [Obj(model="fixture",choices=[Obj(delta=Obj(content="Fixture [1]."))])]
    return Obj(model="fixture",choices=[Obj(message=Obj(content="Fixture [1]."))])

def offline(api,info):
    import psutil
    proc=psutil.Process()
    rows=[]; startcpu=proc.cpu_times(); rss=[proc.memory_info().rss]
    with patch.object(main,"guard",return_value=(False,None)),patch.object(pipeline,"default_execute_chat",stub):
        for c in CASES:
            captured={}
            def observe(*a,**kw):
                found,ms=timed(search_enterprise_knowledge,*a,**kw)
                captured.update(raw=[d["source"] for d in found],search_ms=ms)
                return found
            def rank(*a,**kw):
                found,ms=timed(rerank_documents,*a,**kw)
                captured["rank_ms"]=ms
                return found
            with patch.object(pipeline,"default_search",observe), patch.object(pipeline,"default_rerank",rank):
                resp,ms=timed(api.post,"/query",json={"q":c["query"],"return_trace":True},headers=HEAD)
            data=resp.json()
            final=[d["source"] for d in data.get("retrieval_trace",[])]
            rows.append(dict(id=c["id"],http=resp.status_code,ms=ms,final=final,status=data.get("status"),**captured))
            rss.append(proc.memory_info().rss)
    cp=proc.cpu_times()
    result={"inputs":info,"rows":rows,"rss_sample_peak_mib":max(rss)/2**20,
        "cpu_seconds":(cp.user-startcpu.user)+(cp.system-startcpu.system),"fixture_sha256":hashlib.sha256((HERE/"fixture.json").read_bytes()).hexdigest()}
    summary={}
    for stage in ["raw","final"]:
        for k in [1,3,5,10]:
            values=[metrics(row.get(stage,[]),c["gold"],k) for c,row in zip(CASES,rows) if c["gold"]]
            summary[f"{stage}@{k}"]={m:statistics.mean(v[m] for v in values) for m in values[0]}
    result["metrics"]=summary
    result["latency_ms"]={k:percentiles([r[k] for r in rows if k in r]) for k in ["ms","rank_ms","search_ms"]}
    save("retrieval",result)

    checks={}; queries=[]
    def spy(q,**kwargs):
        queries.append(q); return search_enterprise_knowledge(q,**kwargs)
    with patch.object(chat,"guard",return_value=(False,None)), patch.object(chat,"execute_gateway_chat",stub),patch.object(chat,"search_enterprise_knowledge",spy):
        for n,q in enumerate(["hello","How do Alder service leases expire?","How is it renewed?","And the timeout?"]):
            before=len(queries)
            response=api.post("/v1/chat/stream",json={"q":q,"thread_id":"audit-follow","retrieval_mode":"rrf"},headers=HEAD)
            checks[f"turn{n}"]={"q":q,"retrieval_inputs":queries[before:],"events":[e for e,d in events(response)]}
    for route in ["/query","/v1/chat/stream"]:
        checks["missing_key"+route]=api.post(route,json={"q":"hello"}).status_code
    checks["other_owner_read"]=api.get("/v1/threads/audit-follow",headers={"X-API-Key":"fixture-two"}).status_code
    detail=api.get("/v1/threads/audit-follow",headers=HEAD).json()
    checks["other_owner_feedback"]=api.post("/v1/feedback",headers={"X-API-Key":"fixture-two"},json={"message_id":detail["messages"][-1]["id"],"rating":"up"}).status_code
    with patch.object(main,"guard",return_value=(False,None)):
        for label,patches in [
            ("vector_exception",[patch.object(pipeline,"default_search",side_effect=RuntimeError("fixture storage unavailable"))]),
            ("provider_exception",[patch.object(pipeline,"default_execute_chat",side_effect=RuntimeError("fixture provider unavailable"))]),
            ("empty_completion",[patch.object(pipeline,"default_execute_chat",return_value=Obj(choices=[]))])]:
            with patches[0]:
                r=api.post("/query",json={"q":CASES[0]["query"],"retrieval_mode":"rrf"},headers=HEAD)
                checks[label]={"http":r.status_code,"answer":r.json().get("answer"),"status":r.json().get("status")}
    def interrupted(**kwargs):
        yield Obj(model="fixture",choices=[Obj(delta=Obj(content="partial"))])
        raise TimeoutError("fixture interruption")
    with patch.object(chat,"guard",return_value=(False,None)),patch.object(chat,"execute_gateway_chat",interrupted):
        r=api.post("/v1/chat/stream",json={"thread_id":"interrupted","q":"hello"},headers=HEAD)
        checks["interrupted"]={"http":r.status_code,"events":[name for name,d in events(r)],
                "stored_roles":[m["role"] for m in api.get("/v1/threads/interrupted",headers=HEAD).json()["messages"]]}
    checks["load"]={}
    for concurrency in [1,4]:
        def read(_):
            r,ms=timed(api.get,"/v1/threads/audit-follow",headers=HEAD)
            return [r.status_code,ms]
        start=time.perf_counter()
        with ThreadPoolExecutor(max_workers=concurrency) as pool: results=list(pool.map(read,range(80)))
        checks["load"][concurrency]={"samples":results,"rps":80/(time.perf_counter()-start),"ms":percentiles([r[1] for r in results])}
    save("behavior",checks)

def live(api,info):
    assert info["count"] and set(info["indexed"])==set(FIX["docs"])
    results=[]
    for c in CASES:
        if c["id"] not in FIX["live_ids"]: continue
        trace={}
        def wrap_guard(*args):
            value,ms=timed(original_guard,*args);trace["guard_ms"]=ms;trace["guard_reason"]=getattr(value,"reason",None);return value
        def wrap_generate(**kwargs):
            t=time.perf_counter()
            try: return original_gen(**kwargs)
            finally: trace["generation_ms"]=(time.perf_counter()-t)*1000
        original_guard=main.guard;original_gen=pipeline.default_execute_chat
        with patch.object(main,"guard",wrap_guard),patch.object(pipeline,"default_execute_chat",wrap_generate):
            r,ms=timed(api.post,"/query",json={"q":c["query"],"return_trace":True},headers=HEAD)
        d=r.json()
        results.append(dict(id=c["id"],http=r.status_code,ms=ms,status=d.get("status"),answer=d.get("answer"),
                     sources=[x["source"] for x in d.get("retrieval_trace",[])],usage=d.get("usage"),model=d.get("model_used"),**trace))
        save("live",results)
        if len(results)>=3 and all((x["http"]>=500 or x.get("guard_reason") in ("infra_error","invalid_json","quota_exhausted")) for x in results[-3:]):
            break

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("mode",choices=["offline","live"]);args=parser.parse_args()
    with patch.object(main,"check_models_availability",return_value={"warnings":[]}),TestClient(main.app) as api:
        info=build()
        (offline if args.mode=="offline" else live)(api,info)

