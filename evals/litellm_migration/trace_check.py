"""Check planner trace metadata with a synthetic provider and an in-memory LangChain collector."""
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

out = Path(__file__).resolve().parent
sys.path.insert(0, str(out.parents[1]))
os.environ.update(LANGSMITH_TRACING="false", LOGFIRE_SEND_TO_LOGFIRE="false", LOGFIRE_TOKEN="")
from app.gateway import client
from langchain_core.tracers.context import collect_runs

sentinel = "fixture-private-provider-credential"
response = SimpleNamespace(model="fixture-model", usage=SimpleNamespace(
    prompt_tokens=2, completion_tokens=1, total_tokens=3),
    choices=[SimpleNamespace(message=SimpleNamespace(content="amber"))])
with patch.object(client.settings, "GROQ_API_KEY", sentinel), patch.object(
        client.litellm, "completion", return_value=response), collect_runs() as collector:
    message = client.get_langchain_llm("planner").invoke("fixture question")
traces = collector.traced_runs
wire = json.dumps([r.model_dump() if hasattr(r, "model_dump") else r.dict() for r in traces], default=str)
live_log = (out.parents[1]/"scratch/litellm-verified.log").read_bytes()
key = client.settings.GROQ_API_KEY
report = {"trace_count": len(traces), "planner_trace": any(r.name == "planner" for r in traces),
          "model_in_message": message.response_metadata.get("model_name"), "usage": message.usage_metadata,
          "credential_in_trace": sentinel in wire,
          "configured_groq_key_in_local_live_log": any(key.encode(enc) in live_log for enc in ("utf-8","utf-16-le")) if key else None}
(out/"trace-check.json").write_text(json.dumps(report, indent=2), encoding="utf8")
assert report["planner_trace"] and not report["credential_in_trace"]
assert report["configured_groq_key_in_local_live_log"] is False
