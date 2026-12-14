from concurrent.futures import ThreadPoolExecutor
import time
from unittest.mock import Mock

import pytest

from app.guardrails import single_call
from app.services.retrieval import embedding, ranking_service
from app.services.retrieval.links import select_context


def doc(name, text):
    return {"id": text, "source": name, "content": text}


def test_distant_link_preserves_primary_and_bounds():
    query = "Who operates the Harbor checkout application?"
    first = doc("guide", "Harbor checkout application deployment.")
    anchor = doc("guide", "Harbor checkout uses the Silk Road gateway.")
    endpoint = doc("registration", "Team Stone manages the Silk Road gateway.")
    noise = [doc("more", str(n)) for n in range(28)]
    pool = [first, anchor, *noise[:25], endpoint]
    selected = [first, *noise[:4]]
    result = select_context(query, pool, selected)
    assert result[:3] == [first, anchor, endpoint]
    assert len(result) == 5
    assert select_context(query, pool, []) == []
    assert select_context(query, [first, anchor, *noise, endpoint], selected) == selected


def test_ambiguous_link_does_not_override_selection():
    a = doc("invoice", "The invoice exporter depends on key BL-320.")
    b = doc("owners", "The owner of BL-320 is Wood.")
    c = doc("other", "BL-320 now belongs to Cove.")
    q = "Who owns the invoice exporter?"
    assert select_context(q, [a,b,c], [a]) == [a]
    assert select_context(q, [a,b], [a]) == [a,b]


def test_revision_scope_and_no_false_empty():
    a = doc("old", "Retired index size is 21.")
    b = doc("new", "Active index size is 27. This replaces retired settings.")
    assert select_context("What is the index size?", [a,b], [a,b]) == [b]
    assert select_context("What was the prior size?", [a,b], [a,b]) == [a,b]
    assert select_context("What is the index size?", [a], [a]) == [a]


def test_guard_failure_metadata_requires_explicit_validation_code():
    exc = RuntimeError("json_validate_failed")
    exc.status_code = 400
    assert not single_call._schema_rejection(exc)
    exc.body = {"error":{"code":"json_validate_failed"}}
    assert single_call._schema_rejection(exc)
    exc.status_code = 429
    assert not single_call._schema_rejection(exc)
    assert single_call.GUARD_FORMAT["json_schema"]["strict"]
    assert single_call.parse_and_validate_json('{"decision":"allow","reason":"off_topic"}') is None


@pytest.mark.parametrize("mod,cache,loader,initialize", [
    (embedding, "_active_model", "_load_fallback", "_init"),
    (ranking_service, "_ranker", "Ranker", "_get_ranker"),
])
def test_cold_start_constructs_only_one_model(monkeypatch, mod, cache, loader, initialize):
    monkeypatch.setattr(embedding.settings, "EMBEDDING_BACKEND", "local")
    monkeypatch.setattr(embedding, "_model_type", None)
    monkeypatch.setattr(mod, cache, None)
    create = Mock(side_effect=lambda **kwargs: time.sleep(.05) or object())
    monkeypatch.setattr(mod, loader, create)
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(lambda _: getattr(mod, initialize)(), range(6)))
    assert create.call_count == 1
