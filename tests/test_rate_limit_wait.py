import pytest

import ai_resume_extractor as ex


class _Resp:
    def __init__(self, headers):
        self.headers = headers


class _Err(Exception):
    def __init__(self, status, headers=None, message="rate limited"):
        super().__init__(message)
        self.status_code = status
        self.response = _Resp(headers or {})


@pytest.fixture
def sleeps(monkeypatch):
    calls = []
    monkeypatch.setattr(ex.time, "sleep", lambda s: calls.append(s))
    return calls


def _flaky(error, fail_times=1):
    state = {"n": 0}

    def fn(system, user):
        state["n"] += 1
        if state["n"] <= fail_times:
            raise error
        return "ok"

    return fn, state


def test_parse_duration():
    assert ex._parse_duration("38.7s") == pytest.approx(38.7)
    assert ex._parse_duration("1m2.5s") == pytest.approx(62.5)
    assert ex._parse_duration("21h44m40s") == pytest.approx(78280)
    assert ex._parse_duration("garbage") is None


def test_waits_for_the_reset_time_from_headers(sleeps):
    fn, state = _flaky(_Err(429, {"x-ratelimit-reset-tokens": "30s"}))
    assert ex._call_with_transient_retry("Groq", fn, "s", "u") == "ok"
    assert state["n"] == 2
    assert sleeps == [31.0]


def test_retry_after_header_wins(sleeps):
    fn, _ = _flaky(_Err(429, {"retry-after": "12"}))
    ex._call_with_transient_retry("Groq", fn, "s", "u")
    assert sleeps == [13.0]


def test_daily_quota_is_not_waited_for(sleeps):
    err = _Err(429, message="You exceeded your quota. Please retry in 21h44m40.5s.")
    fn, state = _flaky(err, fail_times=5)
    with pytest.raises(_Err):
        ex._call_with_transient_retry("Gemini", fn, "s", "u")
    assert state["n"] == 1
    assert sleeps == []


def test_other_transient_errors_keep_the_short_delay(sleeps):
    fn, _ = _flaky(_Err(503))
    ex._call_with_transient_retry("Groq", fn, "s", "u")
    assert sleeps == [ex.RETRY_DELAY_SECONDS]


def test_429_without_hint_keeps_the_short_delay(sleeps):
    fn, _ = _flaky(_Err(429))
    ex._call_with_transient_retry("Groq", fn, "s", "u")
    assert sleeps == [ex.RETRY_DELAY_SECONDS]


def test_keeps_waiting_through_a_second_rate_limit(sleeps):
    fn, state = _flaky(_Err(429, {"retry-after": "5"}), fail_times=2)
    assert ex._call_with_transient_retry("Groq", fn, "s", "u") == "ok"
    assert state["n"] == 3
    assert sleeps == [6.0, 6.0]


def test_total_wait_is_capped(sleeps):
    fn, state = _flaky(_Err(429, {"retry-after": "40"}), fail_times=5)
    with pytest.raises(_Err):
        ex._call_with_transient_retry("Groq", fn, "s", "u")
    assert sleeps == [41.0]
    assert state["n"] == 2
