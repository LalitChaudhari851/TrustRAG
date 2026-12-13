"""Direct Groq generation through the in-process LiteLLM SDK."""
import os
import re
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Optional

# Use the SDK's packaged model metadata even on network-isolated deployments.
os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"

import litellm
import logfire
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda
from tenacity import (
    AsyncRetrying, Retrying, RetryCallState, retry_if_exception,
    stop_after_attempt, stop_before_delay, wait_random_exponential,
)

from app.config import settings

litellm.suppress_debug_info = True
litellm.turn_off_message_logging = True
litellm.telemetry = False


def is_daily_quota_exhaustion(exc: Exception) -> bool:
    """Identify a daily token or request quota."""
    msg = str(exc).lower()
    return bool(re.search(r"tokens per day|requests per day|\b(?:tpd|rpd)\b", msg))


def _provider_wait(exc: Exception) -> Optional[float]:
    """
    Extract Retry-After header or message in seconds from 429 response if present.
    Strictly anchored on 'try again in|retry after|wait' to avoid matching arbitrary numbers like 'Limit 200000'.
    Return the provider delay before applying the local wait budget.
    Returns None if daily quota is exhausted.
    """
    if is_daily_quota_exhaustion(exc):
        return None

    msg = str(exc)
    # Check for direct headers attribute if available on HTTP response
    response = getattr(exc, "response", None)
    if response is not None:
        headers = getattr(response, "headers", {})
        retry_after = headers.get("retry-after") or headers.get("Retry-After")
        if retry_after:
            try:
                val = float(retry_after)
                return max(0.0, val)
            except (ValueError, TypeError):
                try:
                    deadline = parsedate_to_datetime(retry_after)
                    return max(0.0, (deadline - datetime.now(timezone.utc)).total_seconds())
                except (ValueError, TypeError, OverflowError):
                    pass
                
    # Search message strictly anchored on 'try again in', 'retry after', or 'wait'
    match = re.search(r"(?:try again in|retry after|wait)\s+([\d\.]+)\s*(ms|s|seconds)?", msg, re.IGNORECASE)
    if match:
        try:
            val = float(match.group(1))
            unit = (match.group(2) or "s").lower()
            if unit == "ms":
                seconds = val / 1000.0
            else:
                seconds = val
            return seconds
        except (ValueError, TypeError):
            pass
    return None


def _extract_retry_after(exc: Exception) -> Optional[float]:
    delay = _provider_wait(exc)
    return min(delay, 20.0) if delay is not None else None


def is_retryable_exception(exc: Exception) -> bool:
    """
    Retry only transient infra/rate issues:
    - HTTP 429 (Transient burst Rate limit)
    - HTTP 503 (Service unavailable / server overloaded)
    - Network / Connection timeouts / Connection errors
    
    NEVER retry client errors (HTTP 400, 401, 403, 404).
    NEVER retry when daily token/request quota (TPD) is exhausted (fail fast).
    """
    if is_daily_quota_exhaustion(exc):
        logfire.error("🛑 Daily quota (TPD/RPD) exhausted on LLM provider. Failing fast without retrying.")
        return False

    msg = str(exc).lower()
    status_code = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    
    delay = _provider_wait(exc)
    if delay is not None and delay > settings.LLM_RETRY_MAX_WAIT:
        return False
    if isinstance(exc, (litellm.APIConnectionError, litellm.Timeout)):
        return True
    if isinstance(status_code, int):
        return status_code in (408, 429, 500, 502, 503, 504)
    if any(term in msg for term in ("400", "401", "403", "404", "invalid_api_key", "model_not_found")):
        return False
    if isinstance(exc, (TimeoutError, ConnectionError)):
        return True
    if any(term in msg for term in ("429", "502", "503", "504", "rate limit", "rate_limit", "timeout", "timed out", "connection error")):
        return True
    return False


def tenacity_wait_with_retry_after(retry_state: RetryCallState) -> float:
    """Custom tenacity wait function: honors Retry-After if available, otherwise exponential jitter."""
    if retry_state.outcome and retry_state.outcome.failed:
        exc = retry_state.outcome.exception()
        if exc is not None:
            retry_after = _provider_wait(exc)
            if retry_after is not None and retry_after > 0:
                # Add a 0.5s safety buffer to the provider's suggested wait
                wait_time = min(retry_after + 0.5, settings.LLM_RETRY_MAX_WAIT)
                logfire.info(f"⏳ Honoring provider Retry-After header: waiting {wait_time:.1f}s")
                return wait_time

    # Default exponential backoff with random jitter between MIN and MAX
    wait_strategy = wait_random_exponential(
        min=settings.LLM_RETRY_MIN_WAIT,
        max=settings.LLM_RETRY_MAX_WAIT
    )
    return wait_strategy(retry_state)


def log_retry_attempt(retry_state: RetryCallState):
    exc = retry_state.outcome.exception()
    logfire.warning("Retrying provider request", attempt=retry_state.attempt_number,
                    error_type=type(exc).__name__)


def _retry_options():
    return dict(stop=stop_after_attempt(max(1, min(settings.LLM_MAX_RETRIES, 8))) |
                     stop_before_delay(settings.PROVIDER_TIMEOUT_SECONDS),
                wait=tenacity_wait_with_retry_after, retry=retry_if_exception(is_retryable_exception),
                before_sleep=log_retry_attempt, reraise=True)


def _models():
    names = [settings.GROQ_MODEL, *(v.strip() for v in settings.GROQ_FALLBACK_MODELS.split(",") if v.strip())]
    if len(names) > 3 or not all(re.fullmatch(r"[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)?", n) for n in names):
        raise ValueError("Configure a primary Groq model and at most two fallback model IDs")
    return list(dict.fromkeys(names))


def _params(model, messages, *, deadline, temperature=0, max_tokens=400, stream=False, response_format=None):
    if not settings.GROQ_API_KEY:
        raise RuntimeError("Groq credentials are missing")
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("Generation budget exhausted")
    params = dict(model="groq/" + model, api_key=settings.GROQ_API_KEY,
                  api_base="https://api.groq.com/openai/v1", messages=messages,
                  temperature=temperature, max_tokens=max_tokens, stream=stream,
                  timeout=remaining, num_retries=0, max_retries=0)
    if stream:
        params["stream_options"] = {"include_usage": True}
    if response_format is not None:
        params["response_format"] = response_format
    return params


def _next_model(index, models, exc):
    if getattr(exc, "status_code", None) in (500, 502, 503, 504):
        return min(index + 1, len(models) - 1)
    return index


def _validate_response(response):
    choices = getattr(response, "choices", None)
    message = getattr(choices[0], "message", None) if choices else None
    content = getattr(message, "content", None)
    if not isinstance(content, str) or not content.strip():
        raise ValueError("Provider returned an empty completion")
    if getattr(choices[0], "finish_reason", None) in ("length", "content_filter"):
        raise RuntimeError("Incomplete provider completion")
    return response


def _checked_stream(chunks):
    finished = False
    try:
        for chunk in chunks:
            finished |= any(c.finish_reason == "stop" for c in chunk.choices)
            yield chunk
        if not finished:
            raise RuntimeError("Provider stream ended before its finish marker")
    finally:
        chunks.close()


async def _checked_async_stream(chunks):
    finished = False
    try:
        async for chunk in chunks:
            finished |= any(c.finish_reason == "stop" for c in chunk.choices)
            yield chunk
        if not finished:
            raise RuntimeError("Provider stream ended before its finish marker")
    finally:
        await chunks.aclose()


def _replay_first(first, chunks):
    try:
        yield first
        yield from chunks
    finally:
        chunks.close()


async def _replay_first_async(first, chunks):
    try:
        yield first
        async for chunk in chunks:
            yield chunk
    finally:
        await chunks.aclose()


def execute_gateway_chat(**params):
    deadline = time.monotonic() + settings.PROVIDER_TIMEOUT_SECONDS
    models = _models()
    index = 0
    for attempt in Retrying(**_retry_options()):
        with attempt:
            logfire.info("Groq completion attempt", model=models[index], attempt=attempt.retry_state.attempt_number)
            try:
                response = litellm.completion(**_params(models[index], deadline=deadline, **params))
                if params.get("stream"):
                    # The SDK can defer network I/O until the first read.
                    chunks = _checked_stream(response)
                    return _replay_first(next(chunks), chunks)
            except Exception as exc:
                index = _next_model(index, models, exc)
                raise
            return _validate_response(response)


async def aexecute_gateway_chat(**params):
    deadline = time.monotonic() + settings.PROVIDER_TIMEOUT_SECONDS
    models = _models()
    index = 0
    async for attempt in AsyncRetrying(**_retry_options()):
        with attempt:
            logfire.info("Async Groq completion attempt", model=models[index], attempt=attempt.retry_state.attempt_number)
            try:
                response = await litellm.acompletion(**_params(models[index], deadline=deadline, **params))
                if params.get("stream"):
                    chunks = _checked_async_stream(response)
                    return _replay_first_async(await anext(chunks), chunks)
            except Exception as exc:
                index = _next_model(index, models, exc)
                raise
            return _validate_response(response)


def get_langchain_llm(feature: str = "rag", max_tokens: int = 50):
    def invoke(prompt):
        response = execute_gateway_chat(messages=[{"role": "user", "content": prompt}],
                                        max_tokens=max_tokens)
        usage = getattr(response, "usage", None)
        return AIMessage(
            content=response.choices[0].message.content,
            response_metadata={"model_name": response.model},
            usage_metadata={"input_tokens": usage.prompt_tokens, "output_tokens": usage.completion_tokens,
                            "total_tokens": usage.total_tokens} if usage else None,
        )

    return RunnableLambda(invoke, name=feature)
