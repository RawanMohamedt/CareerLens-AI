"""
Read the requirement lists of a job description straight from its text.

The lists are a function of the text: the lines under the Requirements,
Responsibilities, Education and Nice-to-have headings, taken as written
(bullet marks and end punctuation removed, nothing reworded or invented).
The analyzer model is only used for the rest (title, field, seniority) and as
a fallback when the text has no recognisable headings.
"""
from __future__ import annotations

import re

_BULLET = re.compile(r"^\s*(?:[-*\u2022\u00b7\u2013\u2014\u25aa\u25cf]+|\d{1,2}[.)])\s+")
_HEADING_END = re.compile(r"[:\-\u2013]?\s*$")

SECTION_WORDS = {
    "responsibilities": (
        "responsibilities", "key responsibilities", "what you will do", "what you'll do",
        "duties", "your role", "the role involves", "day to day", "main tasks",
    ),
    "requirements": (
        "requirements", "required", "qualifications", "must have", "must-have",
        "what we are looking for", "what we're looking for", "what you bring",
        "required skills", "skills", "who you are", "minimum qualifications",
    ),
    "preferred": (
        "nice to have", "nice-to-have", "preferred", "preferred qualifications",
        "bonus", "bonus points", "a plus", "good to have", "preferred skills",
    ),
    "education": ("education", "education requirements"),
    "other": (
        "about the role", "about us", "about the company", "overview", "benefits",
        "what we offer", "why join us", "location", "how to apply", "summary",
    ),
}
_HEADING_LOOKUP = {w: sec for sec, words in SECTION_WORDS.items() for w in words}

_YEARS = re.compile(r"\b\d+\s*(?:\+|(?:-|\u2013|to)\s*\d+)?\s*(?:years?|yrs?)\b", re.I)
_EDUCATION = re.compile(r"\b(?:bachelor|master|degree|diploma|b\.?sc|m\.?sc|phd|doctorate|graduate)\b", re.I)
_PREFERRED_LEAD = re.compile(r"^\s*(?:bonus|nice to have|preferred|a plus|good to have)\s*[:\-\u2013]\s*", re.I)
_PAIR = re.compile(
    r"^(?P<a>.+?\b(?:skills?|ability|knowledge|experience))\s+and\s+(?P<b>[a-z][a-z' /-]{3,})$", re.I
)


def _heading(line: str):
    text = _HEADING_END.sub("", line.strip()).strip().lower()
    if not text or len(text) > 40 or _BULLET.match(line):
        return None
    return _HEADING_LOOKUP.get(text)


def _clean(line: str) -> str:
    text = _BULLET.sub("", line).strip()
    text = re.sub(r"\s+", " ", text)
    return text.rstrip(" .;,")


def _split_pair(item: str) -> list[str]:
    """'Good communication skills and attention to detail' -> two requirements."""
    match = _PAIR.match(item)
    if match and "," not in item and "(" not in item and ":" not in item:
        return [match.group("a").strip(), match.group("b").strip()]
    return [item]


def _list_items(text: str) -> list[str]:
    """'Arabic RTL design, prototyping in Figma, or basic HTML and CSS' -> three items."""
    parts = re.split(r"\s*,\s*(?:or\s+|and\s+)?", text)
    return [p.strip(" .;") for p in parts if p.strip(" .;")]


def parse_job_structure(text: str) -> dict:
    """Return the requirement lists found by heading and bullet. Empty lists when no headings exist."""
    out = {
        "required_skills": [], "preferred_skills": [], "responsibilities": [],
        "experience_requirements": [], "education_requirements": [],
    }
    if not isinstance(text, str):
        return out

    section = None
    saw_heading = False
    for raw in text.splitlines():
        if not raw.strip():
            continue
        head = _heading(raw)
        if head:
            section, saw_heading = head, True
            continue
        if section in (None, "other"):
            continue
        item = _clean(raw)
        if not item:
            continue

        if section == "responsibilities":
            out["responsibilities"].append(item)
        elif section == "education":
            out["education_requirements"].append(item)
        elif section == "preferred" or _PREFERRED_LEAD.match(item):
            rest = _PREFERRED_LEAD.sub("", item)
            out["preferred_skills"].extend(_list_items(rest))
        elif _YEARS.search(item):
            out["experience_requirements"].append(item)
        elif _EDUCATION.search(item):
            out["education_requirements"].append(item)
        else:
            out["required_skills"].extend(_split_pair(item))

    if not saw_heading:
        return {k: [] for k in out}
    return out
