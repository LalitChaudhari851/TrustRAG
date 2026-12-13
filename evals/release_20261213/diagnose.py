"""Fresh synthetic development prompts. Retain only safe provider error categories."""
import json
import os
from pathlib import Path
import sys
import time
from dotenv import load_dotenv
out=Path(__file__).resolve().parent
sys.path.insert(0,str(out.parents[1]))
load_dotenv(out.parents[1]/".env")
os.environ.update(LOGFIRE_SEND_TO_LOGFIRE="false",LANGSMITH_TRACING="false",LANGCHAIN_TRACING_V2="false",
                  QDRANT_CLUSTER_ENDPOINT=":memory:",EMBEDDING_BACKEND="local",HF_HUB_OFFLINE="1")
from app.guardrails.single_call import SINGLE_CALL_SYSTEM_PROMPT, get_guard_llm,parse_and_validate_json

questions=[
    "Who administers the Python build farm and what are the sign-off requirements?",
    "When is the next allowed maintenance window for the payment gateway?",
    "What is the support ticket reference for login migration?",
    "Which release channel handles security patches?",
    "How did the job scheduler change in the latest version?",
    "Who can approve a database failover and what record must they update?",
    "Give the deduplication field for the streaming job and the lifetime of the result.",
    "Which service receives failed callback notifications and when should the job retry?",
    "How do I get an enterprise software license renewal quote?",
    "Which configuration flag disables autoscaling for the test worker?"]
model=get_guard_llm()
rows=[]
allowed={"json_validate_failed","tool_use_failed","invalid_request_error","invalid_prompt",
         "context_length_exceeded","rate_limit_exceeded","invalid_api_key","bad_request"}
for question in questions:
    row=dict(q=question)
    start=time.monotonic()
    try:
        v=model.invoke([{"role":"system","content":SINGLE_CALL_SYSTEM_PROMPT},{"role":"user","content":question}])
        row["decision"]=parse_and_validate_json(v.content)
    except Exception as exc:
        body=getattr(exc,"body",None)
        fields=body.get("error",body) if isinstance(body,dict) else {}
        if not isinstance(fields,dict): fields={}
        categories=[getattr(exc,"code",None),fields.get("code"),fields.get("type")]
        row.update(error=type(exc).__name__,status=getattr(exc,"status_code",None),
                   categories=[s for s in categories if isinstance(s,str) and s in allowed])
    row["ms"]=round(1000*(time.monotonic()-start),1)
    rows.append(row)
    (out/"provider-diagnostic.json").write_text(json.dumps(rows,indent=2))
