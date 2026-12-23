import hashlib
import io
import json
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from types import SimpleNamespace

import docx
import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
from qdrant_client import QdrantClient, models

from app import main
from app.api import auth
from app.api.document_access import DocumentPolicy
from app.api.routes import chat, documents
from app.config import settings
from app.ingestion import processor
from app.ingestion.chunking import splitter
from app.models import feedback_db
from app.services.retrieval import qdrant_service as index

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
