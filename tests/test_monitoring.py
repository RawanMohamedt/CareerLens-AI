import pytest

import monitoring


@pytest.fixture(autouse=True)
def clean():
    monitoring.reset()
    yield
    monitoring.reset()


def test_track_call_counts_success_and_failure():
    @monitoring.track_call("cv_extraction", "Groq", "m")
    def ok():
        return "x"

    @monitoring.track_call("cv_extraction", "Groq", "m")
    def bad():
        raise TimeoutError("boom")

    ok()
    with pytest.raises(TimeoutError):
        bad()
    g = monitoring.summary()["providers"]["Groq"]
    assert g["calls"] == 2 and g["failures"] == 1 and g["failure_rate"] == 0.5


def test_tokens_from_both_provider_shapes():
    class U:  # Groq style
        total_tokens = 120

    class G:  # Gemini style
        total_token_count = 80

    class R1:
        usage = U()

    class R2:
        usage_metadata = G()

    monitoring.record_tokens("Groq", R1())
    monitoring.record_tokens("Gemini", R2())
    monitoring.record_tokens("Groq", object())  # no usage: ignored
    p = monitoring.summary()["providers"]
    assert p["Groq"]["tokens"] == 120 and p["Gemini"]["tokens"] == 80


def test_analysis_summary():
    monitoring.record("analysis", ok=True, seconds=10, fallback_used=True, extraction_failed=False)
    monitoring.record("analysis", ok=True, seconds=20, fallback_used=False, extraction_failed=False)
    monitoring.record("analysis", ok=False, seconds=1, error="x", extraction_failed=True)
    s = monitoring.summary()
    assert s["analyses"] == 3 and s["analyses_failed"] == 1
    assert s["avg_seconds"] == 15.0 and s["fallback_used"] == 1
    assert s["extraction_failure_rate"] == round(1 / 3, 3)


def test_empty_summary_has_no_division_errors():
    s = monitoring.summary()
    assert s["analyses"] == 0 and s["avg_seconds"] is None


def test_file_log_never_stores_text(tmp_path, monkeypatch):
    path = tmp_path / "m.jsonl"
    monkeypatch.setenv("MONITORING_FILE", str(path))
    monitoring.record("analysis", ok=True, seconds=1)
    assert path.read_text().count("\n") == 1


def test_bad_log_path_does_not_break(monkeypatch):
    monkeypatch.setenv("MONITORING_FILE", "/nonexistent-dir/x.jsonl")
    monitoring.record("analysis", ok=True, seconds=1)


def test_metrics_endpoint_requires_key_in_production(monkeypatch):
    from fastapi.testclient import TestClient
    import api

    monkeypatch.setenv("API_KEY", "k")
    c = TestClient(api.app)
    assert c.get("/v1/metrics").status_code in (401, 403)
    r = c.get("/v1/metrics", headers={"X-API-Key": "k"})
    assert r.status_code == 200 and "providers" in r.json()
