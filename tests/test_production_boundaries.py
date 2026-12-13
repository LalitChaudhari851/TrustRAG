import hashlib
from concurrent.futures import ThreadPoolExecutor
import json
from types import SimpleNamespace as Obj

import pytest
from fastapi.testclient import TestClient
from qdrant_client import QdrantClient, models

from app import main
from app.agents import pipeline
from app.api import auth
from app.api.document_access import DocumentPolicy
from app.api.routes import chat
from app.config import settings
from app.models import feedback_db
from app.services.retrieval import qdrant_service
from app.guardrails.single_call import parse_and_validate_json


def test_contradictory_policy_decision_requires_revalidation():
    assert parse_and_validate_json('{"decision":"allow","reason":"unsafe_request"}') is None


def test_exact_clause_requires_unique_source_and_sentence_level_agreement():
    clause = "Which gateway listens on port 8642?"
    doc = {"source":"ops.md","content":"The gateway listens on port 8642."}
    assert pipeline.exact_clause_source(clause, ["8642"], [doc]) == doc
    assert pipeline.exact_clause_source(clause, ["8642"], [doc, dict(doc, source="archive.md")]) is None
    assert pipeline.exact_clause_source(clause, ["8642"], [dict(doc,content="The port is reserved. Ticket 8642 was closed.")]) is None


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "FEEDBACK_DB_PATH", str(tmp_path/"chat.db"))
    monkeypatch.setattr(settings, "CHAT_DATABASE_URL", "")
    monkeypatch.setattr(settings, "AUTH_MODE", "apikey")
    monkeypatch.setattr(settings, "API_KEYS", ["key-one", "key-two", "key-next"])
    monkeypatch.setattr(main, "guard", lambda _: (False, None))
    monkeypatch.setattr(chat, "guard", lambda _: (False, None))
    feedback_db.init_feedback_db()
    client = TestClient(main.app, raise_server_exceptions=False)
    yield client
    client.close()


def policy(tmp_path, monkeypatch, grants):
    path = tmp_path/"policy.json"
    aliases = {"key-one":"first","key-next":"first","key-two":"second"}
    path.write_text(json.dumps({"subjects": grants, "keys": {
        hashlib.sha256(key.encode()).hexdigest(): subject for key,subject in aliases.items()}}))
    monkeypatch.setattr(auth, "document_policy", DocumentPolicy.load(str(path)))


@pytest.mark.parametrize("hybrid", [True, False])
def test_scoped_documents_at_both_api_routes(api, tmp_path, monkeypatch, hybrid):
    monkeypatch.setattr(settings, "ENABLE_EVAL_TRACE", True)
    policy(tmp_path, monkeypatch, {"first":["one.txt"], "second":["two.txt"]})
    index = QdrantClient(":memory:")
    index.create_collection("docs", vectors_config={"dense":models.VectorParams(size=2,distance=models.Distance.COSINE)},
                            sparse_vectors_config={"sparse":models.SparseVectorParams()})
    sparse = models.SparseVector(indices=[1],values=[1.0])
    index.upsert("docs", [models.PointStruct(id=i,vector={"dense":[1.,0.],"sparse":sparse},
                              payload={"source":name,"text":body})
                          for i,name,body in [(1,"one.txt","orange-marker"),(2,"two.txt","purple-marker")]])
    monkeypatch.setattr(qdrant_service, "client", index)
    monkeypatch.setattr(settings, "QDRANT_COLLECTION", "docs")
    monkeypatch.setattr(settings, "HYBRID_SEARCH", hybrid)
    monkeypatch.setattr(qdrant_service, "embed_query", lambda _: [1.,0.])
    monkeypatch.setattr(qdrant_service, "embed_sparse_query", lambda _: sparse)
    monkeypatch.setattr(pipeline, "default_execute_chat", lambda **_: Obj(choices=[Obj(message=Obj(content="Result [1]"))]))
    monkeypatch.setattr(chat, "execute_gateway_chat", lambda **_: [Obj(choices=[Obj(delta=Obj(content="Result [1]"))])])
    for key,visible,hidden in [("key-one","orange-marker","purple-marker"),("key-two","purple-marker","orange-marker")]:
        headers={"X-API-Key":key,"X-Eval-Trace":"true"}
        for route in ["/query","/v1/chat/stream"]:
            r=api.post(route,headers=headers,json={"q":"Which service is enabled?", "retrieval_mode":"rrf"})
            assert r.status_code==200 and visible in r.text and hidden not in r.text
            if route.endswith("stream"):
                assert "event: done" in r.text
    headers={"X-API-Key":"key-one"}
    def verify_owner(index):
        key, visible, hidden = (("key-one", "orange-marker", "purple-marker"),
                                ("key-two", "purple-marker", "orange-marker"))[index % 2]
        response = api.post("/query", headers={"X-API-Key":key, "X-Eval-Trace":"true"},
                            json={"q":"Which service is enabled?", "retrieval_mode":"rrf"})
        assert response.status_code == 200 and visible in response.text and hidden not in response.text
    with ThreadPoolExecutor(max_workers=4) as workers:
        list(workers.map(verify_owner, range(8)))
    threads=api.get("/v1/threads",headers=headers).json()
    assert threads==api.get("/v1/threads",headers={"X-API-Key":"key-next"}).json()
    policy(tmp_path, monkeypatch, {"first":[], "second":["two.txt"]})
    assert api.get("/v1/threads/"+threads[0]["id"],headers=headers).status_code==403
    empty=api.post("/query",headers=headers,json={"q":"Which service is enabled?"}).json()
    assert empty["sources"]==[] and empty["model_used"] is None
    index.close()


def test_trace_requires_deployment_opt_in(api, monkeypatch):
    monkeypatch.setattr(settings, "ENABLE_EVAL_TRACE", False)
    monkeypatch.setattr(pipeline, "default_search", lambda *a, **kw: [])
    monkeypatch.setattr(chat, "search_enterprise_knowledge", lambda *a, **kw: [])
    headers = {"X-API-Key": "key-one", "X-Eval-Trace": "true"}
    body = {"q":"Where are the routing rules?"}
    r = api.post("/query", json=dict(body, return_trace=True), headers=headers)
    assert r.json()["outcome"] == "insufficient_evidence"
    assert not {"retrieval_trace", "context_sent_to_llm"} & r.json().keys()
    stream = api.post("/v1/chat/stream", json=body, headers=headers)
    assert "event: trace" not in stream.text and "insufficient_evidence" in stream.text


def test_client_cancellation_marks_pending_turn_failed(api):
    def tokens(**kwargs):
        yield Obj(choices=[Obj(delta=Obj(content="partial"))])
        yield Obj(choices=[Obj(delta=Obj(content="rest"))])
    owner = "apikey-"+hashlib.sha256(b"key-one").hexdigest()[:12]
    feedback_db.upsert_thread("cancel",owner)
    stream = pipeline.execute_rag_pipeline("hello", thread_id="cancel", user_id=owner,
                                           stream=True, guard_fn=lambda q:(False,None),llm_fn=tokens)
    for name, data in stream:
        if name == "token":
            stream.close()
            break
    result=api.get("/v1/threads/cancel",headers={"X-API-Key":"key-one"}).json()
    assert [x["turn_status"] for x in result["messages"]]==["failed"]
    assert feedback_db.recent_messages("cancel",owner)==[]


def test_guard_outage_records_failed_turn(api, monkeypatch):
    def unavailable(_):
        raise TimeoutError("private upstream detail")
    monkeypatch.setattr(chat, "guard", unavailable)
    headers = {"X-API-Key": "key-one"}
    response = api.post("/v1/chat/stream", headers=headers, json={"q":"hello", "thread_id":"outage"})
    assert "guard_unavailable" in response.text and "private" not in response.text
    assert "event: done" not in response.text
    history = api.get("/v1/threads/outage", headers=headers).json()["messages"]
    assert [m["turn_status"] for m in history] == ["failed"]


@pytest.mark.parametrize("fault", ["stale", "changed", "supplement"])
def test_check_grants_at_selection(api, tmp_path, monkeypatch, fault):
    policy(tmp_path, monkeypatch, {"first":["one.txt"], "second":["two.txt"]})
    calls = []
    def search(q, **kwargs):
        calls.append(kwargs["query_filter"])
        if fault == "changed":
            policy(tmp_path, monkeypatch, {"first":[], "second":["two.txt"]})
        source = "two.txt" if fault == "stale" or len(calls) > 1 else "one.txt"
        return [{"source":source, "content":"The gateway is green."}]
    monkeypatch.setattr(pipeline, "default_search", search)
    monkeypatch.setattr(pipeline, "default_rerank", lambda q, raw, **kwargs: raw)
    monkeypatch.setattr(pipeline, "default_execute_chat", lambda **_: pytest.fail("unexpected generation"))
    response = api.post("/query", headers={"X-API-Key":"key-one"},
                        json={"q":"Which gateway is green and which listens on 8822?"})
    assert response.status_code == 503 and "two.txt" not in response.text
    assert len(calls) == (1 if fault == "stale" else 2)
    assert all(f == calls[0] for f in calls)


def test_bridge_requires_primary_and_distinct_source():
    primary = {"source":"jobs", "content":"The import task invokes Bloom Queue."}
    linked = {"source":"queues", "content":"Bloom Queue is maintained by Team Willow."}
    question = "Who maintains the queue for the import task?"
    assert pipeline.complement(question, [primary, linked], [primary]) == linked
    assert pipeline.complement(question, [linked], []) is None
    assert pipeline.complement(question, [linked], [primary, linked]) is None
    assert pipeline.complement(question, [dict(linked, source="jobs")], [primary]) is None
    assert pipeline.complement(question, [primary]*10 + [linked], [primary]) is None


def test_source_bound_command_format():
    question = "Return only the exact command to display the current task"
    docs = [{"content":"Run task show --current"}]
    assert pipeline.literal_command(question, "`task show --current` [1]", docs) == "task show --current"
    for text in ["task show --all [2]", "unavailable", "task show\n--current [1]"]:
        assert pipeline.literal_command(question, text, docs) == text


@pytest.mark.parametrize("conflict", [False, True])
def test_whole_query_pool_reuse_requires_unambiguous_clause(conflict):
    primary = {"source":"main", "content":"Production listeners use port 8120."}
    secondary = {"source":"test", "content":"Staging uses port 8150."}
    pool = [primary, secondary]
    if conflict:
        pool.append(dict(source="lab", content="The lab uses port 8150."))
    searches = []
    def search(query, **options):
        searches.append(query)
        return pool
    result = pipeline.execute_rag_pipeline(
        "Which environment uses port 8150 and which port is in production?",
        retrieval_mode="tinybert", guard_fn=lambda _: (False, None), search_fn=search,
        rerank_fn=lambda q, docs, **kw: [primary] if primary in docs else [],
        llm_fn=lambda **_: Obj(choices=[Obj(message=Obj(content="Result [1]"))]),
        return_trace=True)
    assert len(searches) == 1
    sources = [d["source"] for d in result["retrieval_trace"]]
    assert sources == (["main"] if conflict else ["main", "test"])


def test_failed_stream_is_durable_and_excluded_from_memory(api, monkeypatch):
    headers={"X-API-Key":"key-one"}
    def interrupted(**kwargs):
        yield Obj(choices=[Obj(delta=Obj(content="partial"))])
        raise TimeoutError("interrupted")
    monkeypatch.setattr(chat, "execute_gateway_chat", interrupted)
    response=api.post("/v1/chat/stream",headers=headers,json={"q":"hello","thread_id":"fault"})
    assert "event: error" in response.text and "event: done" not in response.text
    detail=api.get("/v1/threads/fault",headers=headers).json()
    assert [(m["role"],m["turn_status"]) for m in detail["messages"]]==[("user","failed")]
    principal="apikey-"+hashlib.sha256(b"key-one").hexdigest()[:12]
    assert feedback_db.recent_messages("fault",principal)==[]


def test_empty_provider_is_not_a_success(api, monkeypatch):
    headers={"X-API-Key":"key-one"}
    monkeypatch.setattr(pipeline,"default_execute_chat",lambda **_:Obj(choices=[]))
    assert api.post("/query",headers=headers,json={"q":"hello"}).status_code==503
    monkeypatch.setattr(chat,"execute_gateway_chat",lambda **_:[])
    response=api.post("/v1/chat/stream",headers=headers,json={"q":"hello","thread_id":"empty"})
    assert "event: error" in response.text and "event: done" not in response.text
    assert api.get("/v1/threads/empty",headers=headers).json()["messages"][0]["turn_status"]=="failed"
