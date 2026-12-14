"""Non-destructive release checks. No network or credentials required."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app import main
from app.api.errors import map_exception_to_error_event
from app.config import settings
from app.ingestion import processor


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setattr(settings, "AUTH_MODE", "apikey")
    monkeypatch.setattr(settings, "API_KEYS", ["unit-test-only"])
    monkeypatch.setattr(settings, "ENABLE_GRAPH_PREVIEW", False)
    return TestClient(main.app, client=("127.0.0.231", 8001))


def test_validation_does_not_echo_prompts(api):
    text = "private-test-input" * 500
    for url in ("/query", "/v1/chat/stream"):
        response = api.post(url, json={"q": text})
        assert response.status_code == 422
        assert "private-test-input" not in response.text
        assert "no-store" in response.headers["cache-control"]
    assert (
        api.post("/v1/feedback", json={"message_id": text, "rating": "up"}).status_code
        == 422
    )


def test_graph_rendering_requires_opt_in_and_authentication(api):
    assert api.get("/graph").status_code == 401
    assert api.get("/graph", headers={"X-API-Key": "unit-test-only"}).status_code == 404
    assert "no-store" in api.get("/v1/threads").headers["cache-control"]


def test_guard_errors_are_not_provider_text():
    event = map_exception_to_error_event(
        RuntimeError("guard_blocked private-test-input")
    )
    assert event["code"] == "guard_blocked"
    assert "private-test-input" not in event["message"]


def test_startup_rejects_wildcard_cors(api, monkeypatch):
    monkeypatch.setattr(settings, "CORS_ORIGINS", ["*"])
    with pytest.raises(RuntimeError, match="CORS"):
        with api:
            pass


def test_storage_init_failure_closes_checkpoint_pool(api, monkeypatch):
    for name in ("check_models_availability", "init_embeddings", "get_checkpointer"):
        monkeypatch.setattr(main, name, Mock())
    monkeypatch.setattr(settings, "GUARD_MODE", "single_call")
    monkeypatch.setattr(
        main, "init_feedback_db", Mock(side_effect=RuntimeError("database unavailable"))
    )
    close = Mock()
    monkeypatch.setattr(main, "close_checkpointer", close)
    with pytest.raises(RuntimeError, match="database unavailable"):
        with api:
            pass
    close.assert_called_once()


def test_readiness_checks_storage_and_sparse_index(api, monkeypatch):
    from app.services.retrieval import embedding, qdrant_service

    monkeypatch.setattr(settings, "HYBRID_SEARCH", True)
    params = SimpleNamespace(
        vectors={"dense": SimpleNamespace(size=2)}, sparse_vectors={}
    )
    index = Mock()
    index.get_collection.return_value = SimpleNamespace(
        points_count=2, config=SimpleNamespace(params=params)
    )
    monkeypatch.setattr(qdrant_service, "client", index)
    monkeypatch.setattr(embedding, "get_embedding_dim", lambda: 2)
    monkeypatch.setattr(
        main, "get_connection", Mock(side_effect=RuntimeError("private-test-input"))
    )
    assert api.get("/ready").status_code == 503
    main.get_connection.assert_not_called()
    params.sparse_vectors["sparse"] = object()
    response = api.get("/ready")
    assert response.status_code == 503
    assert "private-test-input" not in response.text
    main.get_connection.assert_called_once()


def test_manifest_recovers_after_longer_windows_lock(tmp_path, monkeypatch):
    target = tmp_path / "state.json"
    monkeypatch.setattr(processor, "MANIFEST_FILE", str(target))
    processor.save_manifest({"before": 1})
    replace = processor.os.replace
    denied = PermissionError("busy")
    denied.winerror = 5
    calls = []

    def publish(source, dest):
        calls.append(1)
        if len(calls) < 7:
            assert processor.load_manifest() == {"before": 1}
            raise denied
        return replace(source, dest)

    monkeypatch.setattr(processor.os, "replace", publish)
    monkeypatch.setattr(processor.time, "sleep", Mock())
    processor.save_manifest({"after": 2})
    assert processor.load_manifest() == {"after": 2}
    assert len(calls) == 7


def test_permanent_failure_keeps_old_manifest(tmp_path, monkeypatch):
    target = tmp_path / "state.json"
    monkeypatch.setattr(processor, "MANIFEST_FILE", str(target))
    processor.save_manifest({"before": 1})
    monkeypatch.setattr(
        processor.os, "replace", Mock(side_effect=PermissionError("busy"))
    )
    with pytest.raises(PermissionError):
        processor.save_manifest({"after": 2})
    assert processor.load_manifest() == {"before": 1}
    assert list(tmp_path.iterdir()) == [target]
    target.write_text("{", encoding="utf8")
    with pytest.raises(RuntimeError, match="manifest"):
        processor.load_manifest()
