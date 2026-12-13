import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, Mock

import pytest

from app.gateway import client


@pytest.fixture(autouse=True)
def configure(monkeypatch):
    monkeypatch.setattr(client.settings, "GROQ_MODEL", "primary")
    monkeypatch.setattr(client.settings, "GROQ_FALLBACK_MODELS", "secondary")
    monkeypatch.setattr(client.settings, "GROQ_API_KEY", "fixture")
    monkeypatch.setattr(client.settings, "LLM_RETRY_MIN_WAIT", 0)
    monkeypatch.setattr(client.settings, "LLM_RETRY_MAX_WAIT", 0)


@pytest.mark.parametrize("status,expected", [(503, "secondary"), (429, "primary")])
def test_model_routing(monkeypatch, status, expected):
    exc = RuntimeError("temporary")
    exc.status_code = status
    response = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="ok"))])
    complete = Mock(side_effect=[exc, response])
    monkeypatch.setattr(client.litellm, "completion", complete)
    assert client.execute_gateway_chat(messages=[]) is response
    calls = [c.kwargs for c in complete.call_args_list]
    assert [c["model"] for c in calls] == ["groq/primary", "groq/" + expected]
    assert all(c["api_key"] == "fixture" and c["num_retries"] == 0 for c in calls)


def test_async_empty_completion(monkeypatch):
    complete = AsyncMock(return_value=SimpleNamespace(choices=[]))
    monkeypatch.setattr(client.litellm, "acompletion", complete)
    with pytest.raises(ValueError, match="empty completion"):
        asyncio.run(client.aexecute_gateway_chat(messages=[]))
    complete.assert_awaited_once()


def test_unterminated_stream_is_closed_without_replay(monkeypatch):
    chunk = SimpleNamespace(choices=[SimpleNamespace(finish_reason=None)])
    stream = MagicMock()
    stream.__iter__.return_value = iter([chunk])
    complete = Mock(return_value=stream)
    monkeypatch.setattr(client.litellm, "completion", complete)
    it = client.execute_gateway_chat(messages=[], stream=True)
    assert next(it) is chunk
    with pytest.raises(RuntimeError, match="finish marker"):
        next(it)
    stream.close.assert_called_once()
    complete.assert_called_once()


def test_delay_beyond_budget_fails_fast():
    exc = RuntimeError("rate limit")
    exc.status_code = 429
    exc.response = SimpleNamespace(headers={"Retry-After": "90"})
    assert not client.is_retryable_exception(exc)


def test_stream_can_fall_back_before_first_chunk(monkeypatch):
    exc = RuntimeError("provider unavailable")
    exc.status_code = 503
    primary = MagicMock()
    primary.__iter__.side_effect = exc
    secondary = MagicMock()
    final = SimpleNamespace(choices=[SimpleNamespace(finish_reason="stop")])
    secondary.__iter__.return_value = iter([final])
    complete = Mock(side_effect=[primary, secondary])
    monkeypatch.setattr(client.litellm, "completion", complete)
    assert list(client.execute_gateway_chat(messages=[], stream=True)) == [final]
    assert [c.kwargs["model"] for c in complete.call_args_list] == ["groq/primary", "groq/secondary"]
    primary.close.assert_called_once()
    secondary.close.assert_called_once()


def test_authentication_failure_skips_fallback(monkeypatch):
    exc = RuntimeError("authorization failed")
    exc.status_code = 401
    complete = Mock(side_effect=exc)
    monkeypatch.setattr(client.litellm, "completion", complete)
    with pytest.raises(RuntimeError, match="authorization failed"):
        client.execute_gateway_chat(messages=[])
    complete.assert_called_once()


def test_async_stream_failure_closes_without_replay(monkeypatch):
    async def delayed_failure():
        yield SimpleNamespace(choices=[SimpleNamespace(finish_reason=None)])
        raise ConnectionError("stream interrupted")

    stream = MagicMock()
    stream.__aiter__.side_effect = delayed_failure
    stream.aclose = AsyncMock()
    complete = AsyncMock(return_value=stream)
    monkeypatch.setattr(client.litellm, "acompletion", complete)

    async def consume():
        chunks = await client.aexecute_gateway_chat(messages=[], stream=True)
        return [chunk async for chunk in chunks]

    with pytest.raises(ConnectionError, match="interrupted"):
        asyncio.run(consume())
    stream.aclose.assert_awaited_once()
    complete.assert_awaited_once()
