import io
import logging
import os
import time
import zipfile

import pytest
from fastapi.testclient import TestClient

import security
from security import UploadRejected, validate_upload

from test_api import CV, JD  # noqa: F401  (shared fixtures)

MB = 1024 * 1024


def _pdf(pages=1):
    from pypdf import PdfWriter

    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _docx(extra=None):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", "<w:document/>")
        for name, content in (extra or {}).items():
            z.writestr(name, content)
    return buf.getvalue()


# ---- file validation -------------------------------------------------------

def test_real_files_pass():
    assert validate_upload(_pdf(2), "cv.pdf", max_bytes=MB) == "pdf"
    assert validate_upload(_docx(), "cv.docx", max_bytes=MB) == "docx"
    assert validate_upload("Jane, Python developer".encode(), "cv.txt", max_bytes=MB) == "txt"


@pytest.mark.parametrize("data,name,code", [
    (b"", "cv.pdf", "empty_file"),
    (b"MZ\x90\x00 not a pdf", "cv.pdf", "content_mismatch"),
    (b"just text", "cv.docx", "content_mismatch"),
    (b"PK\x03\x04 broken", "cv.docx", "corrupt_file"),
    (b"%PDF-1.4 but broken", "cv.pdf", "corrupt_file"),
    (b"\x00\x01\x02binary", "cv.txt", "content_mismatch"),
    (b"text", "cv.exe", "unsupported_file_type"),
    (b"text", "cv", "unsupported_file_type"),
])
def test_bad_files_are_rejected(data, name, code):
    with pytest.raises(UploadRejected) as error:
        validate_upload(data, name, max_bytes=MB)
    assert error.value.code == code


def test_size_pages_and_zip_bomb_limits():
    with pytest.raises(UploadRejected) as error:
        validate_upload(b"a" * (MB + 1), "cv.txt", max_bytes=MB)
    assert error.value.code == "file_too_large"
    with pytest.raises(UploadRejected) as error:
        validate_upload(_pdf(5), "cv.pdf", max_bytes=MB, max_pdf_pages=3)
    assert error.value.code == "too_many_pages"
    bomb = _docx({"word/big.bin": b"0" * (60 * MB)})
    with pytest.raises(UploadRejected) as error:
        validate_upload(bomb, "cv.docx", max_bytes=100 * MB)
    assert error.value.code == "file_too_large"


def test_encrypted_pdf_is_rejected():
    from pypdf import PdfReader, PdfWriter

    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(_pdf())))
    writer.encrypt("secret")
    buf = io.BytesIO()
    writer.write(buf)
    with pytest.raises(UploadRejected) as error:
        validate_upload(buf.getvalue(), "cv.pdf", max_bytes=MB)
    assert error.value.code == "encrypted_file"


def test_limit_text():
    assert security.limit_text("abc", 10) == "abc"
    assert len(security.limit_text("a" * 100, 10)) == 10
    assert security.limit_text(None) == ""


# ---- rate limit ------------------------------------------------------------

def test_rate_limiter_blocks_then_recovers():
    now = [0.0]
    limiter = security.RateLimiter(2, 60.0, clock=lambda: now[0])
    assert limiter.check("a") == 0 and limiter.check("a") == 0
    assert limiter.check("a") > 0
    assert limiter.check("b") == 0  # other keys are separate
    now[0] = 61.0
    assert limiter.check("a") == 0


def test_rate_limit_zero_means_off():
    limiter = security.RateLimiter(0)
    assert all(limiter.check("a") == 0 for _ in range(100))


# ---- log hygiene and retention --------------------------------------------

def test_redact_removes_contact_details_and_keys():
    text = "mail jane.doe@example.com phone +20 102 660 8240 key gsk_abcdefghijklmnop1234 password=hunter2"
    out = security.redact(text)
    for secret in ("jane.doe@example.com", "660 8240", "gsk_abcdefghijklmnop1234", "hunter2"):
        assert secret not in out
    assert "score=73.6" in security.redact("score=73.6 seconds=12.5")


def test_log_filter_redacts_messages_and_exceptions(caplog):
    logger = logging.getLogger("careerlens.test_redact")
    security.install_log_redaction("careerlens.test_redact")
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
    try:
        try:
            raise ValueError("bad row for owner@example.com")
        except ValueError:
            logger.exception("failed for %s", "owner@example.com")
    finally:
        logger.removeHandler(handler)
    assert "owner@example.com" not in stream.getvalue()


def test_purge_old_files(tmp_path):
    old, new = tmp_path / "a_analysis.json", tmp_path / "b_analysis.json"
    other = tmp_path / "keep.txt"
    for path in (old, new, other):
        path.write_text("{}")
    long_ago = time.time() - 10 * 86400
    os.utime(old, (long_ago, long_ago))
    os.utime(other, (long_ago, long_ago))
    assert security.purge_old_files(tmp_path, 7) == 1
    assert not old.exists() and new.exists() and other.exists()
    assert security.purge_old_files(tmp_path, 0) == 0


def test_short_ref_hides_the_name():
    ref = security.short_ref("Jane Doe CV.pdf")
    assert "Jane" not in ref and len(ref) == 8 and ref == security.short_ref("Jane Doe CV.pdf")


# ---- API -------------------------------------------------------------------

@pytest.fixture
def client(monkeypatch):
    import job_description_analyzer, learning_advisor, main

    monkeypatch.setattr(main, "analyze_cv", lambda path: dict(CV))
    monkeypatch.setattr(job_description_analyzer, "analyze_job_description", lambda text: dict(JD, provider="Test"))
    monkeypatch.setattr(learning_advisor, "ask_ai_for_resources", lambda names, target_role="": [])
    monkeypatch.delenv("API_KEY", raising=False)
    monkeypatch.delenv("APP_ENV", raising=False)
    import api
    return TestClient(api.app)


def _post(client, cv=("cv.txt", b"some cv text", "text/plain"), headers=None):
    return client.post("/v1/analyze", files={"cv_file": cv}, data={"job_text": "Junior designer"}, headers=headers or {})


def test_production_without_key_refuses(client, monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    r = _post(client)
    assert r.status_code == 503 and r.json()["error"]["code"] == "api_key_not_configured"


def test_production_with_key_requires_it(client, monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("API_KEY", "k-123")
    assert _post(client).status_code == 401
    assert _post(client, headers={"X-API-Key": "wrong"}).status_code == 401
    assert _post(client, headers={"X-API-Key": "k-123"}).status_code == 200


def test_development_without_key_still_works(client):
    assert _post(client).status_code == 200


def test_health_needs_no_key_in_production(client, monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    assert client.get("/health").status_code == 200


def test_rate_limit_returns_429(client, monkeypatch):
    monkeypatch.setenv("API_RATE_LIMIT_PER_MINUTE", "2")
    assert _post(client).status_code == 200
    assert _post(client).status_code == 200
    r = _post(client)
    assert r.status_code == 429 and r.json()["error"]["code"] == "rate_limited"


def test_rate_limit_is_per_api_key(client, monkeypatch):
    monkeypatch.setenv("API_KEY", "k")
    monkeypatch.setenv("API_RATE_LIMIT_PER_MINUTE", "1")
    assert _post(client, headers={"X-API-Key": "k"}).status_code == 200
    assert _post(client, headers={"X-API-Key": "k"}).status_code == 429
    # A wrong key is refused before it can use up the real key's allowance.
    assert _post(client, headers={"X-API-Key": "nope"}).status_code == 401


def test_fake_pdf_and_broken_docx_are_rejected(client):
    r = _post(client, cv=("cv.pdf", b"this is not a pdf at all", "application/pdf"))
    assert r.status_code == 422 and r.json()["error"]["code"] == "content_mismatch"
    r = _post(client, cv=("cv.docx", b"PK\x03\x04 broken", "application/octet-stream"))
    assert r.status_code == 422 and r.json()["error"]["code"] == "corrupt_file"


def test_too_many_pages_is_rejected(client, monkeypatch):
    monkeypatch.setenv("API_MAX_PDF_PAGES", "2")
    r = _post(client, cv=("cv.pdf", _pdf(4), "application/pdf"))
    assert r.status_code == 413 and r.json()["error"]["code"] == "too_many_pages"


def test_provider_error_text_is_not_returned(client, monkeypatch):
    import main

    def boom(path):
        raise RuntimeError("Groq error org-123 account secret@example.com quota")

    monkeypatch.setattr(main, "analyze_cv", boom)
    r = _post(client)
    assert r.status_code == 502
    assert "org-123" not in r.text and "secret@example.com" not in r.text


def test_cv_text_and_contacts_are_not_logged(client, caplog):
    caplog.set_level(logging.DEBUG)
    r = _post(client, cv=("cv.txt", b"Jane Doe jane.private@example.com +201012345678", "text/plain"))
    assert r.status_code == 200
    logged = " ".join(record.getMessage() for record in caplog.records)
    assert "jane.private@example.com" not in logged and "Jane Doe" not in logged
