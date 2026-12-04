"""Skill gap priorities and a learning roadmap. No LLM, no network, no score effect.

Everything here is built from the matching result and fixed tables. Links only
come from KNOWN_PATHS in learning_advisor (official documentation), so there are
no invented URLs. Time estimates are rough and say so.
"""
from __future__ import annotations

from urllib.parse import quote_plus, urlparse

PRIORITIES = ("Critical", "High", "Medium", "Optional")

# domain -> (level of the linked resource, starter project, rough hours to reach a first working result)
DOMAIN_PLAN = {
    "docs.python.org": ("Beginner", "A command-line tool that reads a CSV and prints a summary", 25),
    "fastapi.tiangolo.com": ("Beginner", "A small REST API with 3 endpoints and tests", 12),
    "docs.djangoproject.com": ("Beginner", "A to-do web app with login and a database", 25),
    "www.postgresql.org": ("Beginner", "Design 3 related tables and answer 10 questions with SQL joins", 15),
    "developer.mozilla.org": ("Beginner", "A responsive personal page built without a framework", 20),
    "react.dev": ("Beginner", "A small app with components, state and a list from an API", 20),
    "docs.flutter.dev": ("Beginner", "A two-screen mobile app that loads data", 25),
    "docs.docker.com": ("Beginner", "Put one of your own apps in a container and run it", 8),
    "git-scm.com": ("Beginner", "Use branches and pull requests on one of your own repos", 6),
    "scikit-learn.org": ("Beginner", "Train and evaluate one model on a public dataset", 20),
    "pytorch.org": ("Intermediate", "Train a small network and report its accuracy", 30),
    "help.figma.com": ("Beginner", "Redesign one screen with auto layout and components", 10),
    "www.nngroup.com": ("Intermediate", "Run a 5-person usability test and write the findings", 12),
    "m3.material.io": ("Intermediate", "A small design system: colors, type, 5 components", 15),
    "www.w3.org": ("Intermediate", "Audit one page against the basic accessibility checks", 8),
    "www.odoo.com": ("Intermediate", "A custom Odoo module with one model and one view", 30),
}

# skill keyword -> keywords of a skill that should come first
PREREQUISITES = {
    "django": "python",
    "fastapi": "python",
    "react": "javascript",
    "next.js": "react",
    "kubernetes": "docker",
    "flutter": "dart",
    "postgres": "sql",
}

PRIORITY_RANK = {p: i for i, p in enumerate(PRIORITIES)}
HOURS_PER_WEEK = 8  # a student alongside other work


def _has(names, keyword: str) -> bool:
    return any(keyword in str(n).lower() for n in names)


def classify_gaps(match: dict, known_skills=()) -> list[dict]:
    """Turn the skill part of a matching result into prioritized gaps."""
    skills = (match.get("breakdown") or {}).get("skills") or {}
    missing = list(skills.get("missing_required_skills") or [])
    review = list(skills.get("review_required_skills") or [])
    optional = list(skills.get("missing_optional_skills") or [])
    if not (missing or review or optional) and match.get("skill_gaps"):
        missing = list(match["skill_gaps"])  # older results only carry the combined list
    known = list(known_skills) + list(skills.get("matched_required_skills") or []) + list(skills.get("matched_optional_skills") or [])

    from learning_advisor import match_domain_by_keywords

    gaps = []
    for skill in missing:
        domain, _ = match_domain_by_keywords(str(skill))
        # A missing skill in a field where the candidate already has skills builds on that base.
        related = bool(domain) and any(match_domain_by_keywords(str(k))[0] == domain for k in known)
        if related:
            gaps.append(_gap(skill, "Medium", "missing",
                             f"Required, not found on the CV. You already have related skills, so this builds on them."))
        else:
            gaps.append(_gap(skill, "Critical", "missing",
                             "Required by the job and not found on the CV."))
    for skill in review:
        gaps.append(_gap(skill, "High", "weak_evidence",
                         "Required. Something close is on the CV but it does not clearly show this skill. "
                         "If you have it, add a project or job line that shows it."))
    for skill in optional:
        gaps.append(_gap(skill, "Optional", "optional",
                         "Listed as a plus, not a requirement. Learn it after the required ones."))
    gaps.sort(key=lambda g: PRIORITY_RANK[g["priority"]])
    return gaps


def _gap(skill, priority, gap_type, explanation) -> dict:
    return {"skill": str(skill), "priority": priority, "gap_type": gap_type, "gap_explanation": explanation}


def validate_link(url: str) -> bool:
    """True only for an official page from KNOWN_PATHS or a plain search link."""
    from learning_advisor import KNOWN_PATHS

    try:
        p = urlparse(str(url))
    except ValueError:
        return False
    if p.scheme != "https" or not p.netloc:
        return False
    if p.netloc == "www.google.com" and p.path == "/search":
        return True
    return p.netloc in KNOWN_PATHS and p.path == KNOWN_PATHS[p.netloc]


def safe_link(skill: str, url: str | None) -> tuple[str, str]:
    """Return (name, url); anything that is not a trusted page becomes a search link."""
    if url and validate_link(url):
        return ("Official guide", url)
    return (f"Search: {skill} official guide", f"https://www.google.com/search?q={quote_plus(f'{skill} official documentation guide')}")


def build_roadmap(match: dict, known_skills=(), links_by_skill: dict | None = None) -> dict:
    """Ordered steps with prerequisites, a project and a rough time for each gap."""
    from learning_advisor import match_domain_by_keywords

    gaps = classify_gaps(match, known_skills)
    skills = (match.get("breakdown") or {}).get("skills") or {}
    have = list(known_skills) + list(skills.get("matched_required_skills") or []) + list(skills.get("matched_optional_skills") or [])
    gap_names = [g["skill"] for g in gaps]
    links_by_skill = links_by_skill or {}

    steps = []
    for g in gaps:
        low = g["skill"].lower()
        domain, _ = match_domain_by_keywords(g["skill"])
        level, project, hours = DOMAIN_PLAN.get(domain, ("Beginner", f"A small project that uses {g['skill']} end to end", 15))
        prereqs = []
        for key, pre in PREREQUISITES.items():
            if key in low and not _has(have, pre):
                prereqs.append(pre)
        url = links_by_skill.get(g["skill"]) or (f"https://{domain}{__import__('learning_advisor').KNOWN_PATHS[domain]}" if domain else None)
        name, url = safe_link(g["skill"], url)
        steps.append({
            **g,
            "prerequisites": prereqs,
            "prerequisites_in_gaps": [p for p in prereqs if _has(gap_names, p)],
            "resource_level": level if validate_link(url) and "google.com" not in url else "Search",
            "resource_name": name,
            "resource_url": url,
            "project": project,
            "estimated_hours": hours,
        })

    # A step whose prerequisite is also a gap goes after it.
    ordered: list[dict] = []
    pending = steps[:]
    while pending:
        placed = False
        for s in pending:
            waits = [p for p in s["prerequisites_in_gaps"]
                     if any(p in o["skill"].lower() for o in pending if o is not s)]
            if not waits:
                ordered.append(s)
                pending.remove(s)
                placed = True
                break
        if not placed:  # cycle guard
            ordered.extend(pending)
            break

    total = sum(s["estimated_hours"] for s in ordered if s["priority"] != "Optional")
    for i, s in enumerate(ordered, 1):
        s["order"] = i
    return {
        "steps": ordered,
        "required_hours": total,
        "required_weeks": round(total / HOURS_PER_WEEK, 1),
        "note": f"Rough estimate for a first working result at about {HOURS_PER_WEEK} hours a week. Real time depends on your starting level.",
    }
