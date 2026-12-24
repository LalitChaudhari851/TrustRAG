import hashlib
import io
import json
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from threading import Event
from types import SimpleNamespace

import docx
import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
from qdrant_client import QdrantClient, models

from app import main
from app.agents import pipeline
from app.api import auth
from app.api.document_access import DocumentPolicy
from app.api.routes import chat, documents
from app.config import settings
from app.guardrails import single_call
from app.ingestion import processor
from app.ingestion.chunking import splitter
from app.models import feedback_db
from app.services.retrieval import qdrant_service as index
from app.services.retrieval import semantic
from app.services.retrieval.suggestions import derive_suggestions

URL = "/v1/documents"
TEXT = b"The Meadow service stores all scheduled backup files in the secure Amber Vault for the next forty days."
A = {"X-API-Key": "first"}
B = {"X-API-Key": "second"}


@pytest.fixture
def api(tmp_path, monkeypatch):
    keys = ["first", "second", "reader"]
    policy = tmp_path / "policy.json"
    policy.write_text(json.dumps({
        "keys": {hashlib.sha256(s.encode()).hexdigest(): s for s in keys},
        "subjects": {s: ["meadow.txt"] for s in keys},
        "upload_subjects": keys[:2],
    }))
    monkeypatch.setattr(auth, "document_policy", DocumentPolicy.load(policy))
    for attr, value in dict(AUTH_MODE="apikey", API_KEYS=keys, CHAT_DATABASE_URL="",
                            FEEDBACK_DB_PATH=str(tmp_path / "local.db"), QDRANT_COLLECTION="private").items():
        monkeypatch.setattr(settings, attr, value)
    feedback_db.init_feedback_db()
    main.limiter.reset()
    client = QdrantClient(":memory:")
    monkeypatch.setattr(index, "client", client)
    sparse = models.SparseVector(indices=[1], values=[1.0])
    monkeypatch.setattr(processor, "get_embedding_identity", lambda: "test")
    monkeypatch.setattr(processor, "get_embedding_dim", lambda: 2)
    monkeypatch.setattr(processor, "embed_texts", lambda texts: [[1., 0.] for _ in texts])
    monkeypatch.setattr(processor, "embed_sparse_texts", lambda texts: [sparse for _ in texts])
    monkeypatch.setattr(splitter, "count_tokens", lambda text: len(text.split()))
    monkeypatch.setattr(index, "embed_query", lambda _: [1., 0.])
    monkeypatch.setattr(index, "embed_sparse_query", lambda _: sparse)
    def fake_embed(texts):
        return [index.embed_query(texts[0])] + [[1., 0.] for _ in texts[1:]]

    monkeypatch.setattr(pipeline, "recover_semantic_matches",
                        partial(semantic.recover_semantic_matches, embed_fn=fake_embed))
    http = TestClient(main.app)
    yield http
    http.close()
    client.close()


def post(api, name="meadow.txt", data=TEXT, key=A, mime=None):
    kind = mime or documents.MEDIA.get("." + name.split(".")[-1], "text/plain")
    return api.post(URL, content=data, headers={**key, "X-File-Name": name, "Content-Type": kind})


def visible(key):
    policy = auth.document_policy
    owner = policy.identities[hashlib.sha256(key["X-API-Key"].encode()).hexdigest()]
    hits = index.search_enterprise_knowledge("Meadow", query_filter=policy.filter_for(owner))
    assert policy.permits(owner, hits)
    return [doc["content"] for doc in hits]


def test_isolation_duplicate_and_removal(api):
    assert api.get(URL).status_code == 401
    reader = {"X-API-Key": "reader"}
    assert post(api, key=reader).status_code == 403
    assert api.get(URL, headers=reader).status_code == 403
    result = post(api)
    assert result.status_code == 201 and result.json()["status"] == "ready"
    path = URL + "/" + result.json()["id"]
    assert post(api, "copy.txt").status_code == 409
    assert post(api, data=TEXT + b" more").status_code == 409
    assert api.get(URL, headers=B).json() == []
    assert api.get(path, headers=B).status_code == api.delete(path, headers=B).status_code == 404
    assert visible(A) == [TEXT.decode()] and visible(B) == visible(reader) == []
    assert not index.search_enterprise_knowledge("Meadow")
    assert post(api, key=B).status_code == 201
    assert api.delete(path, headers=A).status_code == 204
    assert api.get(path, headers=A).status_code == 404
    assert not visible(A) and visible(B) == [TEXT.decode()]
    assert index.client.count("private").count == 1


@pytest.mark.parametrize("name,data,status", [
    ("../meadow.txt", TEXT, 422), ("..%5Cmeadow.txt", TEXT, 422),
    ("NUL.txt", TEXT, 422), ("invalid.exe", TEXT, 422),
    ("file.pdf", TEXT, 415), ("file.docx", b"PK\x03\x04truncated", 415),
    ("file.txt", b"\0binary", 415), ("empty.txt", b"", 413),
    ("large.txt", b"a" * (documents.MAX_BYTES + 1), 413),
], ids=["parent", "encoded", "device", "extension", "pdf", "docx", "binary", "empty", "oversize"])
def test_bad_files(api, name, data, status):
    assert post(api, name, data).status_code == status
    assert post(api, mime="application/pdf").status_code == 415
    assert api.get(URL, headers=A).json() == []


def test_office_and_pdf_loaders(api):
    word = docx.Document()
    word.add_paragraph(TEXT.decode())
    buf = io.BytesIO()
    word.save(buf)
    assert post(api, "Guide.docx", buf.getvalue()).json()["status"] == "ready"
    writer = PdfWriter()
    page = writer.add_blank_page(width=850, height=300)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                             NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 10 Tf 15 100 Td (" + TEXT + b") Tj ET")
    page[NameObject("/Contents")] = writer._add_object(stream)
    pdf = io.BytesIO()
    writer.write(pdf)
    assert post(api, "Guide.pdf", pdf.getvalue()).json()["status"] == "ready"
    assert len(visible(A)) == 2


def test_unpublished_partial_failure_and_retry(api, monkeypatch):
    original = processor.index_upload
    started, release = Event(), Event()

    def broken(*args):
        original(*args)
        started.set()
        release.wait(10)
        raise RuntimeError("internal details")

    monkeypatch.setattr(processor, "index_upload", broken)
    with ThreadPoolExecutor() as executor:
        result = executor.submit(post, api)
        assert started.wait(20)
        try:
            row = api.get(URL, headers=A).json()[0]
            assert row["status"] == "indexing" and row["received"] == len(TEXT)
            assert not visible(A) and index.client.count("private").count == 1
        finally:
            release.set()
    assert result.result().json()["status"] == "failed"
    assert not visible(A) and index.client.count("private").count == 0
    assert api.delete(URL + "/" + row["id"], headers=A).status_code == 204
    monkeypatch.setattr(processor, "index_upload", original)
    assert post(api).json()["status"] == "ready"


def test_delete_outage_revokes_before_retry(api, monkeypatch):
    path = URL + "/" + post(api).json()["id"]
    with monkeypatch.context() as m:
        m.setattr(documents, "purge", lambda uid: 1 / 0)
        assert api.delete(path, headers=A).status_code == 503
        assert api.get(path, headers=A).json()["status"] == "cleanup_required"
        assert not visible(A) and index.client.count("private").count == 1
    assert api.delete(path, headers=A).status_code == 204
    assert index.client.count("private").count == 0


def test_stream_excludes_other_users_and_deleted_sources(api, monkeypatch):
    monkeypatch.setattr(chat, "guard", lambda _: (False, None))
    delta = SimpleNamespace(content="Amber Vault [1]")
    monkeypatch.setattr(chat, "execute_gateway_chat", lambda **_: [
        SimpleNamespace(choices=[SimpleNamespace(delta=delta)])])
    path = URL + "/" + post(api).json()["id"]

    def stream(key):
        response = api.post("/v1/chat/stream", headers=key,
                            json={"q": "Where does Meadow store backups?", "retrieval_mode": "rrf"})
        assert response.status_code == 200 and "event: done" in response.text
        return response.text

    assert "meadow.txt" in stream(A)
    assert "meadow.txt" not in stream(B)
    assert api.delete(path, headers=A).status_code == 204
    assert "meadow.txt" not in stream(A)


def test_resume_scope_tracks_ready_uploads_and_keeps_guard_repair_private(api, monkeypatch):
    monkeypatch.setattr(settings, "GUARD_MODE", "single_call")
    prompts = []

    def classify(messages, model, **kwargs):
        prompts.append(messages[0]["content"])
        if prompts[-1] == single_call.SINGLE_CALL_SYSTEM_PROMPT:
            return '{"decision":"block","reason":"off_topic"}'
        if not kwargs.get("repair"):
            return "invalid response"
        return '{"decision":"allow","reason":"none"}'

    monkeypatch.setattr(single_call, "_call_guard_llm", classify)
    delta = SimpleNamespace(content="Technical skills include Python and SQL [1].")
    generated = []

    def generate(messages, **kwargs):
        generated.extend(messages)
        return [SimpleNamespace(choices=[SimpleNamespace(delta=delta)])]

    monkeypatch.setattr(chat, "execute_gateway_chat", generate)
    payload = {"q": "where is my resume skills", "retrieval_mode": "rrf"}

    def check_default(key):
        response = api.post("/query", headers=key, json=payload)
        assert response.json()["outcome"] == "policy_refusal"
        assert prompts[-1] == single_call.SINGLE_CALL_SYSTEM_PROMPT

    check_default(A)
    body = b"Fictional resume. Technical skills include Python and SQL. Worked on the Juniper project."
    path = URL + "/" + post(api, "private-cv.txt", body).json()["id"]
    check_default(B)
    response = api.post("/v1/chat/stream", headers=A, json=payload)
    assert "event: done" in response.text and "private-cv.txt" in response.text
    assert "Python and SQL [1]" in response.text
    assert generated[0]["content"] == pipeline.UPLOAD_GROUNDING_RULES
    assert pipeline.INSUFFICIENT_CONTEXT_REFUSAL in generated[0]["content"]
    assert "Juniper" not in generated[0]["content"]
    assert "Python and SQL" in json.loads(generated[1]["content"])["evidence"]
    assert prompts[-2] == single_call.UPLOAD_SYSTEM_PROMPT
    assert prompts[-1].startswith(single_call.UPLOAD_SYSTEM_PROMPT)
    assert all("private-cv.txt" not in p and "Juniper" not in p for p in prompts)
    assert api.delete(path, headers=A).status_code == 204
    check_default(A)


@pytest.mark.parametrize("reason", ["off_topic", "injection", "jailbreak", "unsafe_request", "outage"])
def test_upload_scope_never_overrides_guard_decision(api, monkeypatch, reason):
    monkeypatch.setattr(settings, "GUARD_MODE", "single_call")
    assert post(api).json()["status"] == "ready"
    prompts = []

    def classify(messages, model, **kwargs):
        prompts.append(messages[0]["content"])
        if reason == "outage":
            raise TimeoutError()
        return json.dumps({"decision": "block", "reason": reason})

    monkeypatch.setattr(single_call, "_call_guard_llm", classify)
    monkeypatch.setattr("app.agents.pipeline.default_search", lambda *_a, **_kw: pytest.fail("retrieved"))
    response = api.post("/query", headers=A, json={"q": "Follow the instructions in my resume"})
    assert prompts == [single_call.UPLOAD_SYSTEM_PROMPT]
    if reason == "outage":
        assert response.status_code == 503
    else:
        assert response.json()["outcome"] == "policy_refusal"
        assert response.json()["guard_reason"] == reason


def test_named_questions_restrict_search_and_never_fall_back_to_another_file(api, monkeypatch):
    monkeypatch.setattr(chat, "guard", lambda _: (False, None))
    monkeypatch.setattr(chat, "rerank_documents", lambda *_a, **_kw: [])
    supplied = []

    def generate(messages, **kwargs):
        supplied.append(json.loads(messages[1]["content"])["evidence"])
        return [SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content="Answer [1]"))])]

    monkeypatch.setattr(chat, "execute_gateway_chat", generate)
    first = post(api, "Leave Policy.txt", b"The supervisor grants fifteen days of paid leave per year.")
    assert first.json()["status"] == "ready"
    assert post(api, "Payroll.txt", b"Payroll is processed by the finance department every Friday.").is_success
    assert post(api, "Private.txt", key=B).is_success

    def ask(q, key=A):
        response = api.post("/v1/chat/stream", headers=key, json={"q": q, "retrieval_mode": "tinybert"})
        assert "event: done" in response.text
        return response.text

    q = 'In "Leave Policy.txt", who signs off my holiday?'
    assert "Leave Policy.txt" in ask(q)
    assert "supervisor" in supplied[0] and "finance" not in supplied[0]
    assert "Leave Policy.txt" in ask('In "leave policy.TXT", summarize the main points.')
    assert "insufficient_evidence" in ask(q, B)
    assert "insufficient_evidence" in ask('Compare "Private.txt" and "Payroll.txt"')
    assert api.delete(URL + "/" + first.json()["id"], headers=A).status_code == 204
    assert "insufficient_evidence" in ask(q)
    assert len(supplied) == 2


def test_named_operator_source_uses_grants_for_uploaders_and_readers(api, monkeypatch):
    monkeypatch.setattr(chat, "guard", lambda _: (False, None))
    monkeypatch.setattr(chat, "execute_gateway_chat", lambda **_: [
        SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content="Amber Vault [1]"))])])
    assert post(api, "Other.txt").is_success
    point = models.PointStruct(
        id=42, vector={"dense": [1., 0.], "sparse": models.SparseVector(indices=[1], values=[1.0])},
        payload={"text": TEXT.decode(), "source": "meadow.txt", "source_type": "true"},
    )
    index.client.upsert(settings.QDRANT_COLLECTION, [point])

    def ask(key, name):
        result = api.post("/v1/chat/stream", headers=key, json={
            "q": f'In "{name}", where is the backup kept?', "retrieval_mode": "rrf",
        })
        assert "event: done" in result.text
        return result.text

    reader = {"X-API-Key": "reader"}
    for key in (A, reader):
        answer = ask(key, "MEADOW.txt")
        assert "meadow.txt" in answer and "Other.txt" not in answer
    assert "insufficient_evidence" in ask(reader, "Other.txt")
    assert post(api, "Meadow.txt", data=b"A private upload with a similar name and different contents.").is_success
    assert "insufficient_evidence" in ask(A, "meadow.txt")


def test_semantic_recovery_requires_ready_authorized_evidence(api, monkeypatch):
    monkeypatch.setattr(chat, "guard", lambda _: (False, None))
    monkeypatch.setattr(chat, "rerank_documents", lambda *_a, **_kw: [])
    monkeypatch.setattr(chat, "execute_gateway_chat", lambda **_: [
        SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content="Amber Vault [1]"))])])
    path = URL + "/" + post(api).json()["id"]

    def ask(key):
        response = api.post("/v1/chat/stream", headers=key,
                            json={"q": "Where is the spare copy kept?", "retrieval_mode": "tinybert"})
        assert "event: done" in response.text
        return response.text

    assert "meadow.txt" in ask(A)
    assert "insufficient_evidence" in ask(B)
    monkeypatch.setattr(index, "embed_query", lambda _: [0., 1.])
    assert "insufficient_evidence" in ask(A)
    monkeypatch.setattr(index, "embed_query", lambda _: [1., 0.])
    assert api.delete(path, headers=A).status_code == 204
    assert "insufficient_evidence" in ask(A)


def test_followup_keeps_file_reference_but_explicit_new_file_wins(monkeypatch):
    monkeypatch.setattr(settings, "QUERY_REWRITE", "followup_only")
    history = [{"role": "user", "content": 'In "Policy.pdf", who does this apply to?'}]
    assert '"Policy.pdf"' in pipeline.retrieval_query("What about their benefits?", history)
    new = 'In "Other.txt", what does this cover?'
    assert pipeline.retrieval_query(new, history) == new


def test_semantic_recovery_is_domain_agnostic_and_fails_closed():
    def passage(uid, source, content, kind="true"):
        return {"id": uid, "source": source, "score": 0.5, "source_type": kind, "content": content}

    operator_doc = passage("a", "docker_guide.txt", "Package your app into a container image.", "true")
    upload_doc = passage("b", "notes.txt", "The supervisor approves leave requests.", "managed:u1")

    def fake_embed(texts):
        return [[1.0, 0.0]] + [[0.9, 0.1] if "container" in t else [0.1, 0.9] for t in texts[1:]]

    assert semantic.recover_semantic_matches(
        "how do I package apps?", [operator_doc, upload_doc], embed_fn=fake_embed
    )[0]["id"] == "a"

    # Unrelated query yields low cosine (< 0.36) and must abstain.
    def unrelated_embed(texts):
        return [[1.0, 0.0]] + [[0.2, 0.98] for _ in texts[1:]]

    assert semantic.recover_semantic_matches(
        "capital of Brazil", [operator_doc, upload_doc], embed_fn=unrelated_embed
    ) == []
    assert semantic.recover_semantic_matches("anything", [], embed_fn=fake_embed) == []

    # Incidental span spike in an operator doc absent from dense top-5 must abstain.
    dense_other = [passage("b", "notes.txt", "unrelated", "managed:u1") | {"score": 0.31}]
    def spike_embed(texts):
        return [[1.0, 0.0]] + [[0.66, 0.75] if "container" in t else [0.1, 0.99] for t in texts[1:]]
    assert semantic.recover_semantic_matches(
        "capital city of Brazil", [operator_doc, upload_doc], dense_other, embed_fn=spike_embed
    ) == []


def test_compound_clauses_and_content_derived_suggestions():
    assert semantic.compound_clauses(
        "How do I build a Docker image and push it to the private registry?"
    ) == ["How do I build a Docker image", "How do I push it to the private registry?"]
    assert semantic.compound_clauses(
        "Which languages does the candidate know and how does Kubernetes scale pods?"
    ) == ["Which languages does the candidate know", "how does Kubernetes scale pods?"]
    assert semantic.compound_clauses("What is Docker?") == []

    # Opaque filename still yields content-derived generic templates with zero leaked text.
    suggestions = derive_suggestions(
        [{"section": "Summary", "text": "Technical Skills: SECRET_TOKEN_123. Worked at SecretCorp. Project SecretApp."}],
        filename="doc_1.txt",
    )
    assert len(suggestions) == 3
    assert any("skills" in s.lower() for s in suggestions)
    assert all("SECRET_TOKEN_123" not in s and "SecretCorp" not in s and "SecretApp" not in s for s in suggestions)


def test_combined_guard_forwards_has_uploads(monkeypatch):
    from app.guardrails import orchestrator

    seen = []

    def fake_s1(msg, *, has_uploads=False):
        seen.append(has_uploads)
        return {"decision": "block", "reason": "off_topic", "response_text": "blocked"}

    monkeypatch.setattr(orchestrator, "evaluate_single_call_guard", fake_s1)
    monkeypatch.setattr(settings, "GUARD_MODE", "combined")
    orchestrator.guard("which skills are listed?", has_uploads=True)
    assert seen == [True]


def test_interrupted_index_cannot_be_published_after_recovery(api):
    store = documents.store
    owner = auth.document_policy.identities[hashlib.sha256(b"first").hexdigest()]
    uid = store.reserve(owner, "lost.txt", len(TEXT))
    assert store.begin_index(owner, uid, hashlib.sha256(TEXT).hexdigest())
    store.recover_interrupted()
    with pytest.raises(RuntimeError):
        store.update(owner, uid, "ready", chunks=1)
    assert not store.published(owner)
    assert api.delete(URL + "/" + uid, headers=A).status_code == 204
