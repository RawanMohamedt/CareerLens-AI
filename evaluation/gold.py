"""Gold answers for the fictional dataset, read from the generated files.

The CVs and jobs in datasets/v1 are written from structured data (see
datasets/v1/build_fixtures.py), so the facts in them are known exactly. This
module reads them back with simple rules for that fixed layout. It is not a CV
parser and must not be used on real CVs. English files only.
"""
from __future__ import annotations

import re
from pathlib import Path

DATASET = Path(__file__).resolve().parent / "datasets" / "v1"
_LANGUAGE_LINE = re.compile(r"\((?:native|fluent|intermediate|basic|advanced|beginner)[^)]*\)", re.I)
_JOB_LINE = re.compile(r"^(?P<title>.+?) - (?P<company>.+) \((?P<dates>[^()]*)\)$")


def _sections(text: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    current = None
    for line in text.splitlines():
        if line.strip() in {"SUMMARY", "EDUCATION", "EXPERIENCE", "PROJECTS", "SKILLS", "CERTIFICATIONS"}:
            current = line.strip()
            out[current] = []
        elif current is not None:
            out[current].append(line.rstrip())
    return out


def cv_gold(text: str) -> dict:
    sec = _sections(text)
    skills = [l[2:].strip() for l in sec.get("SKILLS", []) if l.startswith("- ") and not _LANGUAGE_LINE.search(l)]
    education = [l.strip() for l in sec.get("EDUCATION", []) if l.strip()]
    experience, projects = [], []
    for line in sec.get("EXPERIENCE", []):
        m = _JOB_LINE.match(line.strip())
        if m and not line.startswith("-"):
            experience.append({"title": m["title"], "company": m["company"], "dates": m["dates"]})
    for line in sec.get("PROJECTS", []):
        if line.strip() and not line.startswith("-"):
            projects.append({"name": line.strip()})
    certs = [{"name": l[2:].strip()} for l in sec.get("CERTIFICATIONS", []) if l.startswith("- ")]
    return {
        "skills": skills,
        "education": education,
        "experience": experience,
        "projects": projects,
        "certifications": certs,
    }


def job_text(path: Path) -> str:
    """The job text as the app receives it (no source line, no paraphrase note)."""
    lines = path.read_text(encoding="utf-8").splitlines()
    keep = [l for l in lines if not l.startswith("Source:") and not l.startswith(("Summary of the posting", "ملخص بالعربي"))]
    return "\n".join(keep).strip()


def job_gold(text: str) -> dict:
    """Required skills and responsibilities as bullets under their headings."""
    blocks: dict[str, list[str]] = {}
    current = None
    for line in text.splitlines():
        head = line.strip().rstrip(":").lower()
        if line.strip().endswith(":") and head in {"responsibilities", "requirements", "nice to have", "preferred"}:
            current = head
            blocks[current] = []
        elif current and line.startswith("- "):
            blocks[current].append(line[2:].strip())
        elif current and not line.strip():
            continue
        elif current and not line.startswith("- "):
            current = None
    return {
        "required_skills": blocks.get("requirements", []),
        "responsibilities": blocks.get("responsibilities", []),
    }
