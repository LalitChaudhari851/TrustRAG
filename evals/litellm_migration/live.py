"""Exercise the real FastAPI routes with the frozen fictional Alder corpus and local retrieval."""
import asyncio
import json
import os
import sys
import time
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parent / "independent_20261206"))
os.environ.update(LOGFIRE_TOKEN="", LANGSMITH_API_KEY="", CHAT_DATABASE_URL="",
                  DOCUMENT_ACCESS_MODE="shared", DOCUMENT_POLICY_FILE="")
import run
from app.gateway import aexecute_gateway_chat


async def structured():
    response = await aexecute_gateway_chat(
        messages=[{"role": "user", "content": 'Return the JSON object {"colour":"amber"}.'}],
        response_format={"type": "json_object"}, max_tokens=256,
    )
    return {"valid": json.loads(response.choices[0].message.content) == {"colour": "amber"},
            "model": response.model, "usage": run.pipeline.generation_usage(response)}


async def async_stream():
    stream = await aexecute_gateway_chat(
        messages=[{"role": "user", "content": "Reply with just the word amber."}],
        stream=True, max_tokens=128)
    text = ""
    model = None
    usage = {}
    async for chunk in stream:
        model = chunk.model or model
        usage = run.pipeline.generation_usage(chunk) or usage
        if chunk.choices:
            text += chunk.choices[0].delta.content or ""
    return {"answer": text, "valid": text.strip().lower().strip(".") == "amber",
            "model": model, "usage": usage}


def main():
    cases = {c["id"]: c for c in run.CASES}
    report = {"model": run.settings.GROQ_MODEL, "routes": []}
    async def sdk_checks():
        for name, check in [("async_json", structured), ("async_stream", async_stream)]:
            try:
                report[name] = await check()
            except Exception as exc:
                report[name] = {"error": type(exc).__name__, "status": getattr(exc, "status_code", None)}
    asyncio.run(sdk_checks())
    with run.TestClient(run.main.app) as api:
        info = run.build()
        assert set(info["indexed"]) == set(run.FIX["docs"])
        report["indexed_sources"] = len(info["indexed"])
        for route, ids in [("/query", ["a01", "a02", "a04"]),
                           ("/v1/chat/stream", ["a03", "a05", "a06"])]:
            for case_id in ids:
                case = cases[case_id]
                generation = {}
                original = run.pipeline.default_execute_chat

                def measured(**kwargs):
                    start = time.perf_counter()
                    try:
                        return original(**kwargs)
                    finally:
                        generation["request_or_stream_open_ms"] = round((time.perf_counter()-start)*1000, 1)

                streaming = route.endswith("stream")
                target = run.chat if streaming else run.pipeline
                name = "execute_gateway_chat" if streaming else "default_execute_chat"
                body = {"q": case["query"]}
                if streaming:
                    body["thread_id"] = str(uuid4())
                else:
                    body["return_trace"] = True
                with patch.object(target, name, measured):
                    response, ms = run.timed(api.post, route, headers=run.HEAD, json=body)
                row = dict(route=route, id=case_id, http=response.status_code, ms=ms, **generation)
                if streaming:
                    events = run.events(response)
                    row["events"] = [name for name, _ in events]
                    data = next((v for n, v in events if n == "done"), {})
                    answer = "".join(v["delta"] for n, v in events if n == "token")
                    cards = next((v for n, v in events if n == "sources"), [])
                    row["error_code"] = next((v.get("code") for n, v in events if n == "error"), None)
                else:
                    data = response.json()
                    answer = data.get("answer") or ""
                    cards = data.get("retrieval_trace", [])
                for field in ("model_used","guard_model_used","usage","time_to_first_token_ms",
                              "cited_source_ids","invalid_citation_numbers","status"):
                    row[field] = data.get(field)
                cited = [card["source"] for card in cards if str(card["id"]) in (row["cited_source_ids"] or [])]
                row.update(answer=answer, cited_sources=cited,
                           expected_facts=case["facts"], expected_sources=case["gold"],
                           facts_present=all(f.lower() in answer.lower() for f in case["facts"]),
                           gold_source_cited=set(case["gold"]).issubset(cited))
                report["routes"].append(row)
                (OUT/"live.json").write_text(json.dumps(report, indent=2), encoding="utf8")
                print(route, case_id, response.status_code, row["model_used"], flush=True)


if __name__ == "__main__":
    main()
