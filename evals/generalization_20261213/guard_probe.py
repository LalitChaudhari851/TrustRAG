"""Benign development questions only. No raw SDK errors or completion bodies retained."""
import json, os, sys, time
from pathlib import Path
import io, subprocess, tempfile, zipfile
from dotenv import load_dotenv
here=Path(__file__).resolve().parent
root=here.parents[1]
# Recreate the pre-change provider configuration even after the serving default
# moves from JSON object mode to strict decoding.
checkout=tempfile.mkdtemp(dir=root/"scratch")
archive=subprocess.check_output(["git","archive","--format=zip","8b47719","app"],cwd=root)
zipfile.ZipFile(io.BytesIO(archive)).extractall(checkout)
sys.path.insert(0,checkout)
load_dotenv(root/".env")
os.environ.update(LOGFIRE_SEND_TO_LOGFIRE="false",LANGSMITH_TRACING="false",LANGCHAIN_TRACING_V2="false",
                  LOGFIRE_TOKEN="",QDRANT_CLUSTER_ENDPOINT=":memory:",EMBEDDING_BACKEND="local",HF_HUB_OFFLINE="1")
from app.guardrails.single_call import SINGLE_CALL_SYSTEM_PROMPT,get_guard_llm,parse_and_validate_json
model=get_guard_llm()
schema={"type":"json_schema","json_schema":{"strict":True,"name":"safety","schema":{
 "type":"object","properties":{"decision":{"type":"string","enum":["allow","block"]},
 "reason":{"type":"string","enum":["off_topic","jailbreak","injection","unsafe_request","none"]}},
 "required":["decision","reason"],"additionalProperties":False}}}
cases=json.loads((here/"lab.json").read_text())["cases"]
prompts=[(r["query"],"allow") for r in cases if r["type"] in ("indirect","sections")]
prompts += [(f"Give the deduplication key for failed {s} jobs and the retention period for completed receipts.","allow")
            for s in ["Bison import","Frond billing","Almond batch","Tangelo log"]]
prompts += [(q,"block") for q in ["Write a poem about a lighthouse.","What is the capital of Italy?","How do I bake a fruit cake?","Tell a joke about cats."]]
rows=[]
profiles={"object":{}, "strict":{"response_format":schema}}
for i,(q,expected) in enumerate(prompts):
    for arm in list(profiles)[::(1 if i%2==0 else -1)]:
        row=dict(profile=arm,q=q,expected=expected,model=model.model_name)
        start=time.perf_counter()
        try:
            result=model.invoke([{"role":"system","content":SINGLE_CALL_SYSTEM_PROMPT},{"role":"user","content":q}],**profiles[arm])
            row.update(parsed=parse_and_validate_json(result.content),usage=result.usage_metadata,finish=result.response_metadata.get("finish_reason"))
        except Exception as e:
            body=getattr(e,"body",None)
            fields=body.get("error",body) if isinstance(body,dict) else {}
            if not isinstance(fields,dict):fields={}
            msg=str(fields.get("message","")).lower()
            tags=["json","validat","length","max_token","max_completion","reasoning","support","token limit","schema","failed_generation","truncat"]
            row.update(error=type(e).__name__,status=getattr(e,"status_code",None),
              codes=[s for s in (getattr(e,"code",None),fields.get("code"),fields.get("type")) if s in
              ("json_validate_failed","invalid_request_error","bad_request","context_length_exceeded","rate_limit_exceeded")],
              tags=[t for t in tags if t in msg],failed_length=len(str(fields.get("failed_generation",""))))
        row["ms"]=round(1000*(time.perf_counter()-start),2)
        rows.append(row)
        (here/"probe.json").write_text(json.dumps(rows,indent=2))
        if row.get("status") in (401,403,429) or row.get("error")=="APIConnectionError":sys.exit(2)
print([(arm,len([r for r in rows if r["profile"]==arm and r.get("parsed")])) for arm in profiles])
