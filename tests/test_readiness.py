import json
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from qdrant_client import QdrantClient, models

from app.agents.pipeline import citation_metadata, evidence_messages, format_evidence, retrieval_query, select_evidence
from app.config import settings
from app.ingestion import processor
from app.main import app
from app.models.feedback_db import add_thread_message, init_feedback_db, recent_messages


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "FEEDBACK_DB_PATH", str(tmp_path / "threads.sqlite"))
    init_feedback_db()
    return TestClient(app)


@pytest.mark.parametrize("path", ["/query", "/v1/chat/stream"])
def test_chat_requires_configured_principal(api, monkeypatch, path):
    monkeypatch.setattr(settings, "AUTH_MODE", "apikey")
    monkeypatch.setattr(settings, "API_KEYS", [])
    assert api.post(path, json={"q": "hello"}, headers={"X-API-Key": "fixture"}).status_code == 401
    monkeypatch.setattr(settings, "AUTH_MODE", "oidc")
    assert api.post(path, json={"q": "hello"}).status_code == 503


def test_limits_are_validated_before_inference(api):
    assert api.post("/query", json={"q": "test", "candidate_limit": 101}).status_code == 422
    assert api.post("/query", json={"q": "test"}, headers={"x-reranker-margin": "nan"}).status_code == 422
    assert api.post("/v1/chat/stream", json={"q": "  "}).status_code == 422


def test_owner_only_feedback_and_bounded_history(api):
    for n in range(12):
        message = add_thread_message("t", "owner", "assistant", str(n) + "a" * 1500)
    payload = {"message_id": message, "rating": "up"}
    assert api.post("/v1/feedback", json=payload, headers={"X-User-ID": "other"}).status_code == 404
    assert api.post("/v1/feedback", json=payload, headers={"X-User-ID": "owner"}).status_code == 200
    rows = recent_messages("t", "owner")
    assert [r["content"].rstrip("a") for r in rows] == [str(n) for n in range(6, 12)]
    assert all(len(r["content"]) == 1000 for r in rows)
    assert recent_messages("t", "other") == []


def test_evidence_ids_budget_and_followup(monkeypatch):
    doc = {"id": "chunk-a", "content": "x" * 5000, "source": "guide", "section": "Metrics"}
    context, cards, _ = format_evidence([doc])
    messages = evidence_messages("What is supported?", context)
    assert json.loads(messages[1]["content"])["evidence"].startswith("[1] [Source: guide")
    assert cards[0]["id"] == "chunk-a" and len(cards[0]["snippet"]) == 300
    assert "x" * 4001 not in context
    assert select_evidence("q", [doc], "fusion", Mock(return_value=[]), None, None) == []
    monkeypatch.setattr(settings, "QUERY_REWRITE", "followup_only")
    history = [{"role": "user", "content": "Explain horizontal scaling."}]
    assert "horizontal scaling" in retrieval_query("How is it enabled?", history)
    assert retrieval_query("Describe job scheduling", history) == "Describe job scheduling"


def test_failed_replacement_preserves_index_and_reverted_revision(tmp_path, monkeypatch):
    client = QdrantClient(":memory:")
    monkeypatch.setattr(processor, "PROCESSED_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(processor, "MANIFEST_FILE", str(tmp_path / "manifest.json"))
    monkeypatch.setattr(processor, "get_embedding_dim", lambda: 2)
    monkeypatch.setattr(processor, "split_units", lambda units, **kw: [
        {"chunk_index": 0, "section": "Policy", "text": units[0]["text"]}
    ])
    monkeypatch.setattr(processor, "get_embedding_identity", lambda: "fixture")
    dense = Mock(return_value=[[0.1, 0.9]])
    monkeypatch.setattr(processor, "embed_texts", dense)
    monkeypatch.setattr(processor, "embed_sparse_texts", lambda texts: [models.SparseVector(indices=[1], values=[1.0])])
    processor.ensure_collection_exists(client, "docs")
    path = tmp_path / "guide.md"

    def index(body):
        path.write_text(body, encoding="utf8")
        return processor.process_file(str(path), path.name, "true", client, "docs")

    def contents():
        return [p.payload["text"] for p in client.scroll("docs")[0]]

    index("First revision")
    dense.return_value = []
    with pytest.raises(ValueError):
        index("Second revision")
    assert contents() == ["First revision"]
    dense.return_value = [[0.1, 0.9]]
    index("Second revision")
    assert contents() == ["Second revision"]
    index("First revision")
    assert contents() == ["First revision"]
    client.close()


def test_numeric_citations_resolve_only_to_supplied_evidence():
    cards = [{"id": "stable-b"}, {"id": "stable-a"}]
    result = citation_metadata("See [2] and [7]. Example: `values[0]`. Again [2].", cards)
    assert result == {"cited_source_ids": ["stable-a"], "invalid_citation_numbers": [7]}


def test_recursive_sources_keep_distinct_relative_paths(tmp_path, monkeypatch):
    for folder in ["a", "b"]:
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "guide.md").write_text("fixture", encoding="utf8")
    (tmp_path / "metadata.bin").write_bytes(b"fixture")
    index = Mock()
    monkeypatch.setattr(processor, "process_file", index)
    processor.process_directory(str(tmp_path), "true")
    assert [call.args[1] for call in index.call_args_list] == ["a/guide.md", "b/guide.md"]
