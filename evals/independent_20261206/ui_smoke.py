"""Render the Streamlit entry point and replay a fixture SSE turn, with no network access."""
import json
import os
from pathlib import Path
from unittest.mock import Mock, patch
from streamlit.testing.v1 import AppTest

os.environ["LOGFIRE_TOKEN"] = ""
os.environ["LOGFIRE_SEND_TO_LOGFIRE"] = "false"
here = Path(__file__).resolve().parent
fixture = json.loads((here/"live-stream.json").read_text())[0]
response = Mock(status_code=200, headers={"content-type": "text/event-stream"})
frames = [("sources", [{"id": "test", "source": fixture["sources"][0], "section": "", "snippet": "73 seconds"}]),
          ("token", {"delta": fixture["answer"]}), ("done", fixture["done"])]
response.iter_lines.return_value = iter([line for name, data in frames
                                         for line in ("event: "+name, "data: "+json.dumps(data), "")])
with patch("requests.get", return_value=Mock(status_code=200, json=lambda: {})), patch("requests.post", return_value=response) as post:
    app = AppTest.from_file(str(here.parents[1]/"ui/app.py")).run(timeout=45)
    initial = [e.message for e in app.exception]
    app.chat_input[0].set_value(fixture["query"]).run(timeout=45)
    messages = app.session_state["messages"]
    result = {"initial_exceptions": initial, "turn_exceptions": [e.message for e in app.exception],
              "post_count": post.call_count, "used_stream_route": any(c.args[0].endswith("/v1/chat/stream") for c in post.call_args_list),
              "answer_preserved": any(fixture["answer"] in str(m.get("content","")) for m in messages),
              "roles": [m["role"] for m in messages]}
(here/"ui-smoke.json").write_text(json.dumps(result,indent=2),encoding="utf8")
print(result)
