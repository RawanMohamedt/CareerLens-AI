"""
HTTP service for the CV and job matching pipeline.

Run:   uvicorn api:app --host 0.0.0.0 --port 8000
Keys:  GROQ_API_KEY and GEMINI_API_KEY (read by the analyzers), optional
       API_KEY (when set, every request to /v1/analyze must send it in the
       X-API-Key header), API_TIMEOUT_SECONDS (default 120) and
       API_MAX_UPLOAD_MB (default 10), API_MAX_PDF_PAGES (default 15),
       API_MAX_TEXT_CHARS (default 60000) and API_RATE_LIMIT_PER_MINUTE
       (default 30 per API key, or per client address when there is no key).
       Set APP_ENV=production to make API_KEY mandatory: without it the
       service refuses requests instead of running open.

The service only calls the existing modules and keeps nothing on disk.
"""
from __future__ import annotations

import hmac
import logging
import os
import tempfile
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from pathlib import Path
from typing import Any, Optional

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse

import monitoring
import security

logger = logging.getLogger("careerlens.api")
# Never write emails, phone numbers or keys to the log, even inside an error.
security.install_log_redaction(
    "careerlens", "careerlens.api", "main", "ai_resume_extractor",
    "job_description_analyzer", "skill_extractor", "career_classifier",
)

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}
STATUS_MEANING = {
    "Accepted for Interview": {"ar": "مناسب للمقابلة", "en": "Strong match, ready for interview"},
    "Potentially Suitable": {"ar": "مناسب مبدئيًا", "en": "Potentially suitable"},
    "Needs Review": {"ar": "يحتاج مراجعة", "en": "Needs a human review"},
    "Rejected": {"ar": "غير مناسب حاليًا", "en": "Not a fit for this job right now"},
    "Not Accepted (Seniority / Skill Gap)": {
        "ar": "يحتاج تطوير بسبب فجوة الخبرة أو المهارات",
        "en": "Not accepted because of a seniority or skill gap",
    },
}

app = FastAPI(title="CareerLens API", version="1.0.0")


# =====================================================
# Settings (read at request time so tests and deployments can change them)
# =====================================================

def _timeout_seconds() -> float:
    return float(os.getenv("API_TIMEOUT_SECONDS", "120"))


def _max_upload_bytes() -> int:
    return int(float(os.getenv("API_MAX_UPLOAD_MB", "10")) * 1024 * 1024)


def _max_pdf_pages() -> int:
    return int(os.getenv("API_MAX_PDF_PAGES", str(security.DEFAULT_MAX_PDF_PAGES)))


def _max_text_chars() -> int:
    return int(os.getenv("API_MAX_TEXT_CHARS", str(security.DEFAULT_MAX_TEXT_CHARS)))


def _is_production() -> bool:
    return os.getenv("APP_ENV", "").strip().lower() in {"production", "prod"}


_limiter: Optional[security.RateLimiter] = None


def _rate_limiter() -> security.RateLimiter:
    """One limiter per process, rebuilt if the configured limit changes."""
    global _limiter
    limit = int(os.getenv("API_RATE_LIMIT_PER_MINUTE", "30"))
    if _limiter is None or _limiter.limit != limit:
        _limiter = security.RateLimiter(limit, 60.0)
    return _limiter


class ApiError(Exception):
    def __init__(self, status_code: int, code: str, message: str):
        self.status_code, self.code, self.message = status_code, code, message


@app.exception_handler(ApiError)
async def _api_error_handler(_request, exc: ApiError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.code, "message": exc.message}},
    )


@app.exception_handler(HTTPException)
async def _http_error_handler(_request, exc: HTTPException):
    code = "unauthorized" if exc.status_code == 401 else "http_error"
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": code, "message": str(exc.detail)}},
    )


def require_api_key(request: Request, x_api_key: Optional[str] = Header(default=None)) -> None:
    expected = os.getenv("API_KEY")
    if not expected and _is_production():
        # Running open in production is a mistake, so refuse instead of serving.
        logger.error("APP_ENV=production but API_KEY is not set; refusing requests.")
        raise ApiError(503, "api_key_not_configured", "The service is not configured. Set API_KEY.")
    if expected and not hmac.compare_digest(x_api_key or "", expected):
        raise HTTPException(status_code=401, detail="Missing or wrong X-API-Key header.")

    # Count calls per key, or per client address when the service has no key.
    who = f"key:{security.short_ref(x_api_key)}" if expected else f"ip:{request.client.host if request.client else 'unknown'}"
    wait = _rate_limiter().check(who)
    if wait:
        raise ApiError(429, "rate_limited", f"Too many requests. Try again in {int(wait)} seconds.")


# =====================================================
# Pipeline (same steps as the web app, no saving to disk)
# =====================================================

UPLOAD_CHUNK_BYTES = 1024 * 1024


async def _read_upload(upload: UploadFile, limit: int, field: str) -> bytes:
    """Read an upload in chunks and stop as soon as it passes the size limit.

    Reading the whole file first would let one large request use the memory the
    limit exists to protect, and a compressed DOCX can be far larger when it is
    unpacked than it is on the wire.
    """
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(UPLOAD_CHUNK_BYTES)
        if not chunk:
            break
        total += len(chunk)
        if total > limit:
            raise ApiError(
                413,
                "file_too_large",
                f"{field} is larger than {limit // (1024 * 1024)} MB.",
            )
        chunks.append(chunk)
    return b"".join(chunks)


def _save_temp(data: bytes, suffix: str) -> Path:
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(data)
        return Path(tmp.name)


def _file_text(data: bytes, filename: str) -> str:
    from cv_extractor import extract_text_from_cv

    path = _save_temp(data, Path(filename).suffix.lower())
    try:
        return (extract_text_from_cv(str(path)) or "").strip()
    finally:
        path.unlink(missing_ok=True)


def run_pipeline(cv_bytes: bytes, cv_name: str, job_text: str) -> dict[str, Any]:
    from job_description_analyzer import analyze_job_description
    from learning_advisor import build_advisor_section
    from main import analyze_cv
    from matching_engine import match_cv_to_job
    from parallel import run_cv_and_job

    cv_path = _save_temp(cv_bytes, Path(cv_name).suffix.lower())
    try:
        cv_result, job_data = run_cv_and_job(
            lambda: analyze_cv(cv_path),
            lambda: analyze_job_description(job_text),
        )
    finally:
        cv_path.unlink(missing_ok=True)

    if not cv_result.get("ai_extracted_info"):
        monitoring.record("analysis", ok=False, seconds=0, error="cv_extraction_failed", extraction_failed=True)
        raise ApiError(502, "cv_extraction_failed", "The CV could not be read by the extraction model. Try again.")

    match = match_cv_to_job(cv_result, job_data)
    advisor = build_advisor_section(match)
    return {"cv": cv_result, "job": job_data, "match": match, "advisor": advisor}


def build_response(raw: dict[str, Any], seconds: float, request_id: str) -> dict[str, Any]:
    """Shape the pipeline output into the documented response."""
    from matching_engine import WEIGHTS, normalize_job_requirements

    # The analyzer returns experience_requirements; the engine (and this
    # response) use required_experience_years, so normalize before reporting.
    cv, job, match, advisor = raw["cv"], normalize_job_requirements(raw["job"]), raw["match"], raw["advisor"]
    ai = cv.get("ai_extracted_info") or {}
    breakdown = match.get("breakdown") or {}
    skills = breakdown.get("skills") or {}
    explanations = {e["requirement"]: e for e in skills.get("skill_explanations", [])}

    def skill_items(names):
        out = []
        for name in names:
            e = explanations.get(name, {})
            item = {
                "requirement": name,
                "matched_with": e.get("matched_with"),
                "method": e.get("method"),
                "reason": e.get("reason", ""),
            }
            if e.get("parts"):
                item["parts"] = e["parts"]
            if e.get("similarity") is not None:
                item["similarity"] = e["similarity"]
            out.append(item)
        return out

    status = match.get("status", "")
    meaning = STATUS_MEANING.get(status, {"ar": status or "غير محدد", "en": status or "Unknown"})
    sub_scores = match.get("sub_scores") or {}
    relevance = match.get("relevance") or {}

    return {
        "request_id": request_id,
        "duration_seconds": round(seconds, 1),
        "job_title": match.get("job_title"),
        "score": {
            "overall": match.get("overall_score"),
            "status": status,
            "fit_level": match.get("fit_level"),
            "meaning": meaning,
            "evaluation_coverage": match.get("evaluation_coverage"),
            "seniority_warning": match.get("seniority_warning"),
            "summary": match.get("summary"),
            # Experience and education count in proportion to this. When the gate
            # is below 1 the overall score is lower than the weighted sub-scores,
            # so a client that adds the four sub-scores up needs these numbers.
            "relevance": {
                "score": relevance.get("score"),
                "gate": relevance.get("gate"),
            },
            # How the overall score is built: points per axis, the gate, and
            # the plain reasons the score is not higher.
            "explanation": match.get("score_explanation"),
        },
        "sub_scores": {
            axis: {
                "score": sub_scores.get(axis),
                "weight_percent": WEIGHTS.get(axis),
                "details": (breakdown.get(axis) or {}).get("details"),
            }
            for axis in ("skills", "responsibilities", "experience", "education")
        },
        "skills": {
            "matched": skill_items(skills.get("matched_required_skills", [])),
            "review": skill_items(skills.get("review_required_skills", [])),
            "missing": skill_items(skills.get("missing_required_skills", [])),
            "optional_matched": skills.get("matched_optional_skills", []),
            "optional_missing": skills.get("missing_optional_skills", []),
        },
        "learning_resources": advisor,
        "candidate": {
            "contact": cv.get("contact_info"),
            "skills": ai.get("skills") or cv.get("skills") or [],
            "soft_skills": ai.get("soft_skills") or [],
            "education": ai.get("education") or [],
            "experience": ai.get("experience") or ai.get("work_experience") or [],
            "projects": ai.get("projects") or [],
            "certifications": ai.get("certifications") or [],
            "added_from_text": ai.get("added_from_text") or {},
            "ai_extraction_status": cv.get("ai_extraction_status"),
            # Names of instruction-like patterns found in the CV text (empty list when none).
            "security_flags": cv.get("security_flags") or [],
        },
        "job": {
            "provider": job.get("provider"),
            "required_skills": job.get("required_skills", []),
            "preferred_skills": job.get("preferred_skills", []),
            "responsibilities": job.get("responsibilities", []),
            "education_requirements": job.get("education_requirements", []),
            "required_experience_years": job.get("required_experience_years"),
            "seniority_level": job.get("seniority_level"),
        },
    }


# =====================================================
# Endpoints
# =====================================================

@app.get("/v1/metrics", dependencies=[Depends(require_api_key)])
def metrics() -> dict[str, Any]:
    """Counts since the last restart: response time, provider failures, fallback use, tokens."""
    return monitoring.summary()


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "providers_configured": {
            "groq": bool(os.getenv("GROQ_API_KEY")),
            "gemini": bool(os.getenv("GEMINI_API_KEY")),
        },
    }


_pool = ThreadPoolExecutor(max_workers=int(os.getenv("API_WORKERS", "2")), thread_name_prefix="analyze")


@app.post("/v1/analyze", dependencies=[Depends(require_api_key)])
async def analyze(
    cv_file: UploadFile = File(..., description="CV as PDF, DOCX or TXT"),
    job_text: Optional[str] = Form(default=None, description="Job description as text"),
    job_file: Optional[UploadFile] = File(default=None, description="Job description as PDF, DOCX or TXT"),
) -> dict[str, Any]:
    request_id = uuid.uuid4().hex[:12]
    started = time.monotonic()

    cv_name = cv_file.filename or "cv"
    if Path(cv_name).suffix.lower() not in ALLOWED_EXTENSIONS:
        raise ApiError(415, "unsupported_file_type", "cv_file must be a PDF, DOCX or TXT file.")
    limit = _max_upload_bytes()
    cv_bytes = await _read_upload(cv_file, limit, "cv_file")
    _validate(cv_bytes, cv_name, limit, "cv_file")

    job_source = (job_text or "").strip()
    if job_file is not None and job_file.filename:
        if Path(job_file.filename).suffix.lower() not in ALLOWED_EXTENSIONS:
            raise ApiError(415, "unsupported_file_type", "job_file must be a PDF, DOCX or TXT file.")
        job_bytes = await _read_upload(job_file, limit, "job_file")
        _validate(job_bytes, job_file.filename, limit, "job_file")
        try:
            job_source = await _run(_file_text, job_bytes, job_file.filename)
        except Exception:
            raise ApiError(400, "unreadable_file", "job_file could not be read.")
    job_source = security.limit_text(job_source, _max_text_chars())
    if not job_source:
        raise ApiError(422, "missing_job_description", "Send job_text or job_file with the job description.")

    try:
        raw = await _run(run_pipeline, cv_bytes, cv_name, job_source)
    except ApiError:
        raise
    except FutureTimeout:
        monitoring.record("analysis", ok=False, seconds=round(time.monotonic() - started, 2), error="timeout")
        raise ApiError(504, "timeout", f"The analysis took longer than {_timeout_seconds():.0f} seconds.")
    except ValueError as error:
        raise ApiError(400, "unreadable_file", str(error))
    except RuntimeError as error:
        # The provider's own message can carry account details, so it stays in the log.
        logger.exception("provider failure | request=%s", request_id)
        monitoring.record("analysis", ok=False, seconds=round(time.monotonic() - started, 2),
                          error="provider_failed", extraction_failed=True)
        raise ApiError(502, "provider_failed", "The analysis providers could not finish the request. Try again later.")
    except Exception:
        logger.exception("analysis failed | request=%s", request_id)
        raise ApiError(500, "internal_error", "Unexpected error. See the service log with the request_id.")

    seconds = time.monotonic() - started
    logger.info("analyzed | request=%s | seconds=%.1f", request_id, seconds)
    monitoring.record("analysis", ok=True, seconds=round(seconds, 2),
                      fallback_used=(raw["job"].get("provider") != "Groq"),
                      extraction_failed=False)
    return build_response(raw, seconds, request_id)


_UPLOAD_STATUS = {
    "unsupported_file_type": 415,
    "file_too_large": 413,
    "empty_file": 400,
    "too_many_pages": 413,
}


def _validate(data: bytes, filename: str, limit: int, field: str) -> None:
    """Check an upload by content and turn a rejection into an API error."""
    try:
        security.validate_upload(data, filename, max_bytes=limit, max_pdf_pages=_max_pdf_pages())
    except security.UploadRejected as rejected:
        status = _UPLOAD_STATUS.get(rejected.code, 422)
        raise ApiError(status, rejected.code, f"{field}: {rejected.message}")


async def _run(func, *args):
    """Run blocking work in the pool with the request timeout."""
    import asyncio

    loop = asyncio.get_running_loop()
    future = loop.run_in_executor(_pool, lambda: func(*args))
    try:
        return await asyncio.wait_for(future, timeout=_timeout_seconds())
    except asyncio.TimeoutError:
        raise FutureTimeout()
