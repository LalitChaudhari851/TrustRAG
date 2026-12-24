from types import SimpleNamespace as Obj
from unittest.mock import Mock

import pytest

from app.agents import pipeline
from app.config import _timeout, settings
from app.gateway import client
from app.guardrails import single_call
from app.services.retrieval.coverage import complement


@pytest.mark.parametrize("code,expected", [("json_validate_failed", 2), ("invalid_request_error", 1)])
def test_guard_schema_repair_only_for_confirmed_schema_error(monkeypatch, code, expected):
    error = RuntimeError("private detail")
    error.status_code = 400
    error.code = code
    guard = Mock(side_effect=[error, Obj(content='{"decision":"allow","reason":"none"}')])
    monkeypatch.setattr(single_call, "_call_guard_llm", guard)
    result = single_call.evaluate_single_call_guard("What is the help desk response time?")
    assert guard.call_count == expected
    assert result["decision"] == ("allow" if expected == 2 else "infra_unavailable")
    if expected == 2:
        assert guard.call_args.kwargs["repair"]
        assert guard.call_args.kwargs["deadline"] == guard.call_args_list[0].kwargs["deadline"]
        assert "private detail" not in str(guard.call_args)


def test_untrusted_repair_content_never_replayed(monkeypatch):
    guard = Mock(return_value=Obj(content="untrusted output"))
    monkeypatch.setattr(single_call, "_call_guard_llm", guard)
    with pytest.raises(pipeline.GuardUnavailable):
        pipeline.checked_guard(single_call.guard_single_call, "What is the cloud architecture?")
    assert guard.call_count == 2
    assert "untrusted output" not in str(guard.call_args)


def test_guard_budget_exhaustion_stops_io(monkeypatch):
    llm = Mock()
    monkeypatch.setattr(single_call, "get_guard_llm", lambda _:llm)
    with pytest.raises(TimeoutError):
        single_call._call_guard_llm([], "fixture", deadline=0)
    llm.invoke.assert_not_called()


def test_incomplete_output_is_not_success():
    with pytest.raises(RuntimeError, match="Incomplete"):
        client._validate_response(Obj(choices=[Obj(finish_reason="length",message=Obj(content="partial"))]))
    assert pipeline.generation_outcome(pipeline.INSUFFICIENT_CONTEXT_REFUSAL) == "insufficient_evidence"
    assert pipeline.generation_outcome("A source states this [1].") == "generated"


@pytest.mark.parametrize("value", ["nan","inf","0","-2","121"])
def test_bad_budget_fails_at_configuration(monkeypatch, value):
    monkeypatch.setenv("TEST_BUDGET", value)
    with pytest.raises(ValueError):
        _timeout("TEST_BUDGET","10")


def test_related_sections_and_revision_selection():
    a = dict(id="a",source="index",content="The active billing schedule uses quarterly reports.")
    b = dict(id="b",source="index",content="Billing reports are archived after six years.")
    assert complement("What is the billing schedule and when are reports archived?",[a,b],[a]) == b
    obsolete = dict(id="c",source="other",content="Retired billing schedule uses monthly reports.")
    assert complement("What is the current billing schedule?",[obsolete,a],[obsolete]) == a
    assert complement("What is the current billing schedule?",[a,obsolete],[a]) is None
    assert complement("Compare billing reports and schedules.",[a,b],[a]*5) is None


def test_budget_controls_generation(monkeypatch):
    monkeypatch.setattr(settings,"GROQ_API_KEY","fixture")
    with pytest.raises(TimeoutError):
        client._params("primary",[],deadline=0)


def test_release_image_check_exact_advisory_deferral(monkeypatch):
    import io
    import json
    from scripts import check_release_image

    def fake_urlopen(req, timeout=30):
        payload = json.loads(req.data.decode())
        results = []
        for q in payload["queries"]:
            if q["package"]["name"] == "pillow":
                results.append({"vulns": [{"id": "GHSA-rr9w-vmjp-9cg9"}]})
            elif q["package"]["name"] == "other":
                results.append({"vulns": [{"id": "GHSA-other"}]})
            else:
                results.append({})
        return io.BytesIO(json.dumps({"results": results}).encode())

    monkeypatch.setattr(check_release_image.urllib.request, "urlopen", fake_urlopen)
    pkgs = [("fastapi", "1.0.0"), ("pillow", "13.0.0")]
    deferred = check_release_image.parse_deferred(["pillow==13.0.0:GHSA-rr9w-vmjp-9cg9"])

    # Default (release tags) MUST block.
    blocking, skipped = check_release_image.check(pkgs)
    assert blocking == [{"package": "pillow", "version": "13.0.0", "ids": ["GHSA-rr9w-vmjp-9cg9"]}]
    assert skipped == []

    # Exact deferral suppresses only the exact package, version, and advisory ID.
    blocking, skipped = check_release_image.check(pkgs, deferred=deferred)
    assert blocking == []
    assert skipped == [{"package": "pillow", "version": "13.0.0", "ids": ["GHSA-rr9w-vmjp-9cg9"]}]

    # Any version change or other advisory MUST still block.
    blocking, _ = check_release_image.check([("fastapi", "1.0.0"), ("pillow", "13.0.1")], deferred=deferred)
    assert blocking == [{"package": "pillow", "version": "13.0.1", "ids": ["GHSA-rr9w-vmjp-9cg9"]}]
    blocking, _ = check_release_image.check(pkgs + [("other", "1.0.0")], deferred=deferred)
    assert blocking == [{"package": "other", "version": "1.0.0", "ids": ["GHSA-other"]}]
