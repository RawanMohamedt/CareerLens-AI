"""Light monitoring of the live app. Standard library only, no network.

Counts provider calls, failures, fallback use, tokens, response time and
extraction failures. Nothing here stores CV text, job text, names or file
names: only provider, model, kind, seconds, ok/failed and token counts.

Counters live in memory (reset at restart). To keep a history, set
MONITORING_FILE=path/to/metrics.jsonl and every event is appended there.
`summary()` is what GET /v1/metrics returns.
"""
from __future__ import annotations

import functools
import json
import os
import threading
import time
from collections import defaultdict

_lock = threading.Lock()
_events: list[dict] = []
_MAX_EVENTS = 5000
_tokens = defaultdict(int)


def _write(event: dict) -> None:
    path = os.getenv("MONITORING_FILE", "").strip()
    if not path:
        return
    try:
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(event) + "\n")
    except OSError:
        pass  # monitoring must never break an analysis


def record(kind: str, **fields) -> None:
    event = {"ts": round(time.time(), 1), "kind": kind, **fields}
    with _lock:
        _events.append(event)
        if len(_events) > _MAX_EVENTS:
            del _events[: _MAX_EVENTS // 5]
    _write(event)


def reset() -> None:
    with _lock:
        _events.clear()
        _tokens.clear()


def token_count(response) -> int | None:
    """Total tokens from a Groq or Gemini response, or None when it does not say."""
    try:
        usage = getattr(response, "usage", None)
        if usage is not None and getattr(usage, "total_tokens", None) is not None:
            return int(usage.total_tokens)
        meta = getattr(response, "usage_metadata", None)
        if meta is not None and getattr(meta, "total_token_count", None) is not None:
            return int(meta.total_token_count)
    except Exception:
        pass
    return None


def record_tokens(provider: str, response) -> None:
    n = token_count(response)
    if n:
        record("tokens", provider=provider, tokens=n)


def track_call(kind: str, provider: str, model: str = ""):
    """Decorator for a provider call: records seconds and ok/failed, re-raises errors."""
    def wrap(fn):
        @functools.wraps(fn)
        def inner(*args, **kwargs):
            started = time.monotonic()
            try:
                out = fn(*args, **kwargs)
            except Exception as error:
                record("provider_call", call=kind, provider=provider, model=model, ok=False,
                       seconds=round(time.monotonic() - started, 2), error_type=type(error).__name__)
                raise
            record("provider_call", call=kind, provider=provider, model=model, ok=True,
                   seconds=round(time.monotonic() - started, 2))
            return out
        return inner
    return wrap


def _p95(values: list[float]) -> float | None:
    if not values:
        return None
    values = sorted(values)
    return round(values[min(len(values) - 1, int(len(values) * 0.95))], 2)


def summary() -> dict:
    with _lock:
        events = list(_events)
    calls = [e for e in events if e["kind"] == "provider_call"]
    by_provider: dict[str, dict] = {}
    for e in calls:
        p = by_provider.setdefault(e["provider"], {"calls": 0, "failures": 0, "tokens": 0, "_s": []})
        p["calls"] += 1
        p["failures"] += 0 if e["ok"] else 1
        p["_s"].append(e["seconds"])
    for e in events:
        if e["kind"] == "tokens":
            by_provider.setdefault(e["provider"], {"calls": 0, "failures": 0, "tokens": 0, "_s": []})["tokens"] += e["tokens"]
    for p in by_provider.values():
        s = p.pop("_s")
        p["failure_rate"] = round(p["failures"] / p["calls"], 3) if p["calls"] else None
        p["avg_seconds"] = round(sum(s) / len(s), 2) if s else None
    analyses = [e for e in events if e["kind"] == "analysis"]
    done = [e for e in analyses if e["ok"]]
    extraction_failed = sum(1 for e in analyses if e.get("extraction_failed"))
    return {
        "analyses": len(analyses),
        "analyses_failed": len(analyses) - len(done),
        "avg_seconds": round(sum(e["seconds"] for e in done) / len(done), 1) if done else None,
        "p95_seconds": _p95([e["seconds"] for e in done]),
        "fallback_used": sum(1 for e in analyses if e.get("fallback_used")),
        "extraction_failure_rate": round(extraction_failed / len(analyses), 3) if analyses else None,
        "providers": by_provider,
        "note": "In memory since the last restart. No CV or job text is stored here.",
    }
