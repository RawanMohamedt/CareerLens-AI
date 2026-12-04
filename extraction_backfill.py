"""
Safety net after the language model reads a CV.

A model can skip an item that is plainly in the CV text. This step compares the
model's result with the CV text and adds what it missed: skills found by the
fixed skill list, well known soft skills, and certification lines when the
model returned none. Everything added is listed under "added_from_text" so the
result shows what the model found and what the text check added.
"""
import copy
import re

SOFT_SKILLS = (
    "Communication", "Teamwork", "Collaboration", "Problem Solving", "Time Management",
    "Leadership", "Attention to Detail", "Adaptability", "Critical Thinking",
    "Creativity", "Self-Learning", "Work Ethic", "Emotional Intelligence",
    "Presentation", "Negotiation", "Decision Making",
)

_SPACES = re.compile(r"\s+")


def _norm(text):
    return _SPACES.sub(" ", re.sub(r"[^a-z0-9+#. ]", " ", str(text).lower())).strip()


def _has_phrase(haystack_norm, phrase_norm):
    if not haystack_norm or not phrase_norm:
        return False
    return bool(re.search(r"(?<![a-z0-9+#])" + re.escape(phrase_norm) + r"(?![a-z0-9+#])", haystack_norm))


def _already_listed(item, existing):
    item_norm = _norm(item)
    return any(_has_phrase(_norm(e), item_norm) or _norm(e) == item_norm for e in existing)


def _certification_lines(section_text):
    """Title-like lines of a certifications section (short, not a sentence)."""
    names = []
    for line in str(section_text or "").splitlines():
        line = line.strip(" \t-•*·▪●")
        if not line or line.endswith((".", ":")) or len(line.split()) > 14:
            continue
        if re.search(r"https?://|www\.|@", line, re.I):
            continue
        names.append(line)
    return names


def backfill_from_text(ai_info, text_skills, cleaned_text, sections=None):
    """Return a copy of ai_info with missed skills, soft skills and certifications added."""
    if not isinstance(ai_info, dict):
        return ai_info

    result = copy.deepcopy(ai_info)
    added = {"skills": [], "soft_skills": [], "certifications": []}

    skills = list(result.get("skills") or [])
    for skill in text_skills or []:
        if skill and not _already_listed(skill, skills):
            skills.append(skill)
            added["skills"].append(skill)
    result["skills"] = skills

    soft = list(result.get("soft_skills") or [])
    text_norm = _norm(cleaned_text)
    for name in SOFT_SKILLS:
        if _has_phrase(text_norm, _norm(name)) and not _already_listed(name, soft):
            soft.append(name)
            added["soft_skills"].append(name)
    result["soft_skills"] = soft

    if not result.get("certifications"):
        certs = [{"name": n, "issuer": None, "date": None}
                 for n in _certification_lines((sections or {}).get("certifications"))]
        if certs:
            result["certifications"] = certs
            added["certifications"] = [c["name"] for c in certs]

    result["added_from_text"] = added
    return result
