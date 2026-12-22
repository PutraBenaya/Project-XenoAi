"""Opt-in Gemini to Groq failover for text requests only."""
import os
import re
import threading
import time
from email.utils import parsedate_to_datetime

import requests

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
BUDGET = 45
_lock = threading.Lock()
_resume_at = 0.0


def _delay(response):
    value = response.headers.get("Retry-After", "")
    if value.isdecimal():
        return int(value[:9])
    try:
        return max(0, parsedate_to_datetime(value).timestamp() - time.time())
    except (TypeError, ValueError, OverflowError):
        return 0


def _attempt(provider, model, number, deadline, call, limit):
    start = time.monotonic()
    remaining = deadline - start
    if remaining <= 0:
        raise requests.Timeout("AI deadline exceeded")
    status = "error"
    try:
        reply = call(timeout=min(limit, remaining))
        if time.monotonic() > deadline:
            raise requests.Timeout("AI deadline exceeded")
        if not isinstance(reply, str) or not reply.strip():
            raise ValueError("Empty provider response")
        status = 200
        return reply
    except requests.HTTPError as exc:
        if exc.response is not None:
            status = exc.response.status_code
        raise
    except requests.Timeout:
        status = "timeout"
        raise
    finally:
        safe_model = model if re.fullmatch(r"[\w./:-]{1,100}", model) else "unknown"
        print(f"AI provider={provider} model={safe_model} attempt={number} "
              f"status={status} duration_ms={int((time.monotonic()-start)*1000)}")


def reply(messages, model, primary_key, gemini, compatible):
    global _resume_at
    key = os.getenv("XENO_GROQ_API_KEY", "").strip()
    backup = os.getenv("XENO_GROQ_MODEL", "").strip()
    enabled = os.getenv("XENO_FALLBACK_ENABLED", "").strip().lower() == "true"
    if not (enabled and key and backup and primary_key) or key == primary_key:
        return gemini(messages, model)

    def primary(timeout):
        return gemini(messages, model, timeout=timeout)

    def secondary(timeout):
        return compatible(messages, backup, endpoint=GROQ_URL, api_key=key, timeout=timeout)

    deadline = time.monotonic() + BUDGET
    for number in (1, 2):
        with _lock:
            if time.monotonic() < _resume_at:
                break
        try:
            return _attempt("gemini", model, number, deadline, primary, 15)
        except requests.Timeout:
            break
        except requests.HTTPError as exc:
            response = exc.response
            if response is None or response.status_code not in (429, 503):
                raise
            delay = _delay(response)
            # Explicit server backoff and quota limits apply across chat requests.
            if response.status_code == 429 or delay:
                delay = delay or 30
                with _lock:
                    _resume_at = max(_resume_at, time.monotonic() + delay)
            if number == 2 or response.status_code == 429:
                break
            wait = max(1, delay)
            if time.monotonic() + wait + 10 >= deadline:
                break
            time.sleep(wait)
    return _attempt("groq", backup, 1, deadline, secondary, 20)
