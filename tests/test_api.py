import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import api

FIX = Path(__file__).parent / "fixtures"
CV = json.loads((FIX / "uiux_cv_student.json").read_text(encoding="utf-8"))
JD = json.loads((FIX / "uiux_jd.json").read_text(encoding="utf-8"))


@pytest.fixture
def client(monkeypatch):
    import job_description_analyzer, learning_advisor, main

    monkeypatch.setattr(main, "analyze_cv", lambda path: dict(CV))
    monkeypatch.setattr(job_description_analyzer, "analyze_job_description", lambda text: dict(JD, provider="Test"))
    monkeypatch.setattr(learning_advisor, "ask_ai_for_resources", lambda names, target_role="": [])
    monkeypatch.delenv("API_KEY", raising=False)
    return TestClient(api.app)


def post(client, **kw):
    files = {"cv_file": kw.pop("cv", ("cv.txt", b"some cv text", "text/plain"))}
    if "job_file" in kw:
        files["job_file"] = kw.pop("job_file")
    return client.post("/v1/analyze", files=files, data=kw, headers=kw.pop("headers", {}))


def test_health(client):
    body = client.get("/health").json()
    assert body["status"] == "ok" and set(body["providers_configured"]) == {"groq", "gemini"}


def test_full_response_shape(client):
    r = post(client, job_text="Junior UI/UX Designer needed")
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"request_id", "duration_seconds", "job_title", "score", "sub_scores",
                         "skills", "learning_resources", "candidate", "job"}
    assert 0 <= body["score"]["overall"] <= 100
    assert body["score"]["meaning"]["ar"] and body["score"]["meaning"]["en"]
    assert set(body["sub_scores"]) == {"skills", "responsibilities", "experience", "education"}
    weights = {k: v["weight_percent"] for k, v in body["sub_scores"].items()}
    assert weights == {"skills": 45, "responsibilities": 25, "experience": 20, "education": 10}
    assert set(body["skills"]) >= {"matched", "review", "missing"}
    for item in body["skills"]["matched"] + body["skills"]["review"] + body["skills"]["missing"]:
        assert item["requirement"] and "reason" in item
    assert body["learning_resources"]["type"] in {"recommendations", "encouragement"}
    assert "contact" in body["candidate"] and body["candidate"]["skills"]


def test_job_description_as_file(client):
    r = post(client, job_file=("jd.txt", b"Junior UI/UX Designer", "text/plain"))
    assert r.status_code == 200


def test_missing_job_description_is_422(client):
    r = post(client)
    assert r.status_code == 422 and r.json()["error"]["code"] == "missing_job_description"


def test_unsupported_cv_type_is_415(client):
    r = post(client, job_text="x", cv=("cv.png", b"abc", "image/png"))
    assert r.status_code == 415 and r.json()["error"]["code"] == "unsupported_file_type"


def test_empty_cv_is_400(client):
    r = post(client, job_text="x", cv=("cv.pdf", b"", "application/pdf"))
    assert r.status_code == 400 and r.json()["error"]["code"] == "empty_file"


def test_too_large_is_413(client, monkeypatch):
    monkeypatch.setenv("API_MAX_UPLOAD_MB", "0.0001")
    r = post(client, job_text="x", cv=("cv.pdf", b"a" * 1000, "application/pdf"))
    assert r.status_code == 413 and r.json()["error"]["code"] == "file_too_large"


def test_api_key_is_required_when_configured(client, monkeypatch):
    monkeypatch.setenv("API_KEY", "secret")
    assert post(client, job_text="x").status_code == 401
    ok = client.post("/v1/analyze", files={"cv_file": ("cv.txt", b"a", "text/plain")},
                     data={"job_text": "x"}, headers={"X-API-Key": "secret"})
    assert ok.status_code == 200
    assert client.get("/health").status_code == 200


def test_provider_failure_is_502(client, monkeypatch):
    import job_description_analyzer

    def boom(text):
        raise RuntimeError("Both providers failed")

    monkeypatch.setattr(job_description_analyzer, "analyze_job_description", boom)
    r = post(client, job_text="x")
    assert r.status_code == 502 and r.json()["error"]["code"] == "provider_failed"


def test_timeout_is_504(client, monkeypatch):
    import main

    monkeypatch.setenv("API_TIMEOUT_SECONDS", "0.2")
    monkeypatch.setattr(main, "analyze_cv", lambda path: time.sleep(1) or dict(CV))
    r = post(client, job_text="x")
    assert r.status_code == 504 and r.json()["error"]["code"] == "timeout"


def test_cv_extraction_failure_is_502(client, monkeypatch):
    import main

    monkeypatch.setattr(main, "analyze_cv", lambda path: dict(CV, ai_extracted_info=None))
    r = post(client, job_text="x")
    assert r.status_code == 502 and r.json()["error"]["code"] == "cv_extraction_failed"


def test_score_explains_the_relevance_gate(client):
    """The four sub-scores and the gate must explain the overall score exactly."""
    body = post(client, job_text="Junior UI/UX Designer needed").json()
    relevance = body["score"]["relevance"]
    assert set(relevance) == {"score", "gate"}
    assert 0 <= relevance["gate"] <= 1
    assert 0 <= relevance["score"] <= 100
    sub = body["sub_scores"]
    expected = (
        sub["skills"]["score"] * 45
        + sub["responsibilities"]["score"] * 25
        + (sub["experience"]["score"] * 20 + sub["education"]["score"] * 10) * relevance["gate"]
    ) / 100
    assert body["score"]["overall"] == pytest.approx(expected, abs=0.05)


def test_job_experience_years_are_reported(client, monkeypatch):
    """The analyzer returns experience_requirements; the response must report years."""
    import job_description_analyzer

    jd = dict(JD)
    jd.pop("required_experience_years", None)
    jd["experience_requirements"] = ["5+ years of UI/UX design experience"]
    monkeypatch.setattr(
        job_description_analyzer, "analyze_job_description", lambda text: dict(jd, provider="Test")
    )
    body = post(client, job_text="x").json()
    assert body["job"]["required_experience_years"] == 5


def test_upload_reading_stops_at_the_limit():
    import asyncio
    import io

    from starlette.datastructures import UploadFile

    def read(size):
        upload = UploadFile(file=io.BytesIO(b"a" * size), filename="cv.pdf")
        return asyncio.run(api._read_upload(upload, 1000, "cv_file"))

    assert read(400) == b"a" * 400
    with pytest.raises(api.ApiError) as excinfo:
        read(5000)
    assert excinfo.value.status_code == 413 and excinfo.value.code == "file_too_large"
