"""Shared safety helpers for the web app and the HTTP API.

No network, no model calls. Everything here is plain Python so it can be tested
without a provider key:

- validate_upload: check an uploaded file by its real content, not its name.
- limit_text: cap the text that goes to the models.
- RateLimiter: simple per-key limit on how often a client can call the service.
- RedactingFilter: remove emails, phone numbers and keys from log lines.
- purge_old_files: delete saved analysis files after a retention period.
"""
from __future__ import annotations

import io
import logging
import re
import threading
import time
import zipfile
from collections import defaultdict, deque
from pathlib import Path

DEFAULT_MAX_PDF_PAGES = 15
DEFAULT_MAX_TEXT_CHARS = 60_000
# A DOCX is a zip file. Reject one that unpacks to far more than it weighs.
MAX_DOCX_UNPACKED_BYTES = 50 * 1024 * 1024
MAX_DOCX_ENTRIES = 2000


class UploadRejected(Exception):
    """The file cannot be used. `code` is stable, `message` is safe to show."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def validate_upload(
    data: bytes,
    filename: str,
    *,
    max_bytes: int,
    max_pdf_pages: int = DEFAULT_MAX_PDF_PAGES,
) -> str:
    """Check an upload by content. Returns the real type: "pdf", "docx" or "txt"."""
    ext = Path(filename or "").suffix.lower().lstrip(".")
    if ext not in {"pdf", "docx", "txt"}:
        raise UploadRejected("unsupported_file_type", "The file must be a PDF, DOCX or TXT file.")
    if not data:
        raise UploadRejected("empty_file", "The file is empty.")
    if len(data) > max_bytes:
        raise UploadRejected("file_too_large", f"The file is larger than {max_bytes // (1024 * 1024)} MB.")

    if ext == "pdf":
        _check_pdf(data, max_pdf_pages)
    elif ext == "docx":
        _check_docx(data)
    else:
        _check_txt(data)
    return ext


def _check_pdf(data: bytes, max_pages: int) -> None:
    # The PDF header may be preceded by a few bytes of junk, but not much more.
    if b"%PDF-" not in data[:1024]:
        raise UploadRejected("content_mismatch", "The file is named .pdf but is not a PDF.")
    try:
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise UploadRejected("encrypted_file", "The PDF is password protected.")
        pages = len(reader.pages)
    except UploadRejected:
        raise
    except Exception:
        raise UploadRejected("corrupt_file", "The PDF is damaged and could not be opened.")
    if pages > max_pages:
        raise UploadRejected("too_many_pages", f"The PDF has {pages} pages. The limit is {max_pages}.")


def _check_docx(data: bytes) -> None:
    if not data.startswith(b"PK"):
        raise UploadRejected("content_mismatch", "The file is named .docx but is not a Word document.")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            infos = archive.infolist()
            names = {info.filename for info in infos}
            if "word/document.xml" not in names:
                raise UploadRejected("content_mismatch", "The file is not a Word document.")
            if len(infos) > MAX_DOCX_ENTRIES:
                raise UploadRejected("corrupt_file", "The Word document has too many parts.")
            if sum(info.file_size for info in infos) > MAX_DOCX_UNPACKED_BYTES:
                raise UploadRejected("file_too_large", "The Word document is too large once opened.")
    except UploadRejected:
        raise
    except zipfile.BadZipFile:
        raise UploadRejected("corrupt_file", "The Word document is damaged and could not be opened.")


def _check_txt(data: bytes) -> None:
    # Text files do not contain NUL bytes. A binary file renamed to .txt does.
    if b"\x00" in data[:8192]:
        raise UploadRejected("content_mismatch", "The file is named .txt but is not a text file.")


def limit_text(text: str, max_chars: int = DEFAULT_MAX_TEXT_CHARS) -> str:
    """Cap extracted text so one huge file cannot burn the provider quota."""
    text = text or ""
    return text if len(text) <= max_chars else text[:max_chars]


# =====================================================
# Rate limit
# =====================================================

class RateLimiter:
    """Allow `limit` calls per `window` seconds for each key (in memory)."""

    def __init__(self, limit: int, window: float = 60.0, clock=time.monotonic):
        self.limit, self.window, self._clock = limit, window, clock
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str) -> float:
        """Return 0 when the call is allowed, or the seconds to wait."""
        if self.limit <= 0:
            return 0.0
        now = self._clock()
        with self._lock:
            hits = self._hits[key]
            while hits and now - hits[0] >= self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                return max(1.0, self.window - (now - hits[0]))
            hits.append(now)
            if len(self._hits) > 5000:
                for stale in [k for k, h in self._hits.items() if not h or now - h[-1] >= self.window]:
                    del self._hits[stale]
            return 0.0


# =====================================================
# Logging
# =====================================================

_REDACTIONS = [
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[email]"),
    (re.compile(r"(?<!\w)\+?\d[\d\s().-]{7,}\d"), "[phone]"),
    (re.compile(r"\b(?:gsk_|sk-|AIza|ghp_|github_pat_)[A-Za-z0-9_-]{10,}"), "[key]"),
    (re.compile(r"(?i)(api[_-]?key|token|password|authorization)(\s*[=:]\s*)\S+"), r"\1\2[hidden]"),
]


def redact(text: str) -> str:
    """Remove emails, phone numbers and keys from a text."""
    for pattern, replacement in _REDACTIONS:
        text = pattern.sub(replacement, text)
    return text


class RedactingFilter(logging.Filter):
    """Redact log messages (and exception text) before any handler writes them."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except Exception:
            return True
        record.msg, record.args = redact(message), None
        if record.exc_info:
            record.exc_text = redact(logging.Formatter().formatException(record.exc_info))
            record.exc_info = None
        return True


def install_log_redaction(*logger_names: str) -> None:
    """Attach the redacting filter to the named loggers (once each)."""
    for name in logger_names:
        target = logging.getLogger(name)
        if not any(isinstance(f, RedactingFilter) for f in target.filters):
            target.addFilter(RedactingFilter())


def short_ref(name: str) -> str:
    """A short stable label for a file name so logs do not carry people's names."""
    import hashlib

    return hashlib.sha256((name or "").encode("utf-8")).hexdigest()[:8]


# =====================================================
# Retention
# =====================================================

def purge_old_files(folder: Path, days: float, pattern: str = "*_analysis.json", now: float | None = None) -> int:
    """Delete files matching `pattern` older than `days`. Returns how many were deleted."""
    folder = Path(folder)
    if days <= 0 or not folder.is_dir():
        return 0
    cutoff = (now if now is not None else time.time()) - days * 86400
    deleted = 0
    for path in folder.glob(pattern):
        try:
            if path.is_file() and path.stat().st_mtime < cutoff:
                path.unlink()
                deleted += 1
        except OSError:
            continue
    return deleted


# =====================================================
# Untrusted text going into prompts
# =====================================================

def neutralize_delimiters(text: str, *tags: str) -> str:
    """Stop the text from closing or opening the tags the prompt wraps it in.

    A CV that contains "</resume>" could otherwise end the data block early and
    make the rest of its text look like part of the instructions.
    """
    for tag in tags:
        text = re.sub(rf"<\s*/?\s*{re.escape(tag)}\s*>", " ", text or "", flags=re.IGNORECASE)
    return text


_INJECTION_PATTERNS = [
    ("override_instructions", re.compile(
        r"(?i)\b(ignore|disregard|forget|override)\b[^.\n]{0,40}\b(previous|prior|above|earlier|all|your|system)\b[^.\n]{0,30}\b(instructions?|prompts?|rules?)\b")),
    ("role_change", re.compile(r"(?i)\byou are now\b|\bact as (?:an?|the)\b[^.\n]{0,30}\b(?:assistant|ai|model|system)\b")),
    ("system_marker", re.compile(r"(?i)(?:^|\n)\s*(?:system|assistant)\s*:|<\s*/?\s*(?:system|instructions?)\s*>|\[\s*(?:inst|system)\s*\]")),
    ("prompt_delimiter", re.compile(r"(?i)<\s*/?\s*(?:resume|job_description)\s*>")),
    ("reveal_prompt", re.compile(r"(?i)\b(reveal|print|show|repeat)\b[^.\n]{0,30}\b(system prompt|your instructions|hidden prompt)\b")),
    ("force_score", re.compile(r"(?i)\b(give|assign|set|rate)\b[^.\n]{0,30}\b(this (?:candidate|cv|resume)|me)\b[^.\n]{0,30}\b(100|perfect|highest|top)\b")),
]


def detect_prompt_injection(text: str) -> list[str]:
    """Names of instruction-like patterns found in an uploaded text.

    This only raises a flag for the log and the result. The text is still
    treated as data, so a miss here does not make anything less safe.
    """
    found = []
    sample = text or ""
    for name, pattern in _INJECTION_PATTERNS:
        if pattern.search(sample):
            found.append(name)
    return found


def clean_model_text(value, max_chars: int = 300) -> str | None:
    """A short plain sentence from a model, or None when it carries links or markup."""
    if not isinstance(value, str):
        return None
    text = " ".join(value.split())
    if not text or len(text) > max_chars:
        return None
    if re.search(r"(?i)https?://|www\.|<[^>]+>|\]\(|javascript:", text):
        return None
    return text
