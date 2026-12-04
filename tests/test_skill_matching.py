"""Strong / partial / weak match test set for the skill-matching improvements."""
import json
from pathlib import Path

import pytest

import matching_engine as engine
from matching_engine import (
    canonical_skill,
    evaluate_skills_match,
    explain_skill_requirement,
    match_cv_to_job,
    split_alternatives,
)

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def offline_similarity(monkeypatch):
    monkeypatch.setattr(engine, "load_model", lambda: None)


@pytest.fixture
def jd():
    return json.loads((FIXTURES / "backend_jd.json").read_text(encoding="utf-8"))


def run(name, jd):
    cv = json.loads((FIXTURES / f"backend_cv_{name}.json").read_text(encoding="utf-8"))
    return match_cv_to_job(cv, jd)


def skills(result):
    return result["breakdown"]["skills"]


def test_strong_match(jd):
    r = run("strong", jd)
    assert skills(r)["missing_required_skills"] == []
    assert r["overall_score"] >= 85
    assert r["status"] == "Accepted for Interview"


def test_partial_match(jd):
    r = run("partial", jd)
    assert skills(r)["missing_required_skills"] == ["Docker"]
    assert set(skills(r)["matched_required_skills"]) == {"Python", "FastAPI OR Django", "SQL databases"}
    assert r["status"] == "Potentially Suitable"


def test_weak_match(jd):
    r = run("weak", jd)
    assert len(skills(r)["missing_required_skills"]) == 4
    assert r["overall_score"] < 40
    assert r["status"] == "Rejected"


def test_scores_are_ordered_and_repeatable(jd):
    strong, partial, weak = (run(n, jd)["overall_score"] for n in ("strong", "partial", "weak"))
    assert strong > partial > weak
    assert run("partial", jd)["overall_score"] == partial


def test_every_required_skill_has_a_reason(jd):
    for name in ("strong", "partial", "weak"):
        for item in skills(run(name, jd))["skill_explanations"]:
            assert item["reason"]
            assert item["status"] in {"matched", "review", "missing"}


# ---- normalization -------------------------------------------------------

@pytest.mark.parametrize(
    "cv_skill, requirement",
    [
        ("Python Programming", "Python"),
        ("SQL", "SQL Databases"),
        ("FastAPI Framework", "FastAPI"),
        ("PostgreSQL", "SQL databases"),
        ("MySQL", "Relational databases"),
        ("Postgres", "PostgreSQL"),
        ("JS", "JavaScript"),
        ("RESTful APIs", "REST APIs"),
        ("GitHub", "Version control"),
    ],
)
def test_equivalent_skills_match(cv_skill, requirement):
    assert explain_skill_requirement(requirement, [cv_skill])["status"] == "matched"


@pytest.mark.parametrize(
    "cv_skill, requirement",
    [
        ("SQL", "PostgreSQL"),  # a general skill does not prove a specific one
        ("Java", "JavaScript"),
        ("Flask", "FastAPI OR Django"),
        ("Figma", "Docker"),
    ],
)
def test_distinct_skills_stay_distinct(cv_skill, requirement):
    assert explain_skill_requirement(requirement, [cv_skill])["status"] == "missing"


# ---- alternatives --------------------------------------------------------

def test_split_alternatives():
    assert split_alternatives("FastAPI OR Django") == ["FastAPI", "Django"]
    assert split_alternatives("Python or Java or Go") == ["Python", "Java", "Go"]
    assert split_alternatives("Figma: components, variants") == ["Figma: components, variants"]
    assert split_alternatives("Docker") == ["Docker"]


def test_one_alternative_is_enough_and_both_are_not_required():
    res = evaluate_skills_match(["Django"], ["FastAPI OR Django"])
    assert res["matched_required_skills"] == ["FastAPI OR Django"]
    item = res["skill_explanations"][0]
    assert item["matched_with"] == "Django"
    assert item["method"] == "alternative"


def test_long_alternative_list():
    res = evaluate_skills_match(["Python"], ["Python or Java or Go"])
    assert res["missing_required_skills"] == []


def test_canonical_skill():
    assert canonical_skill("Python Programming") == "python"
    assert canonical_skill("SQL Databases") == "sql"
    assert canonical_skill("Postgres") == "postgresql"


def test_missing_skill_explains_why():
    item = evaluate_skills_match(["Figma"], ["Docker"])["skill_explanations"][0]
    assert item["status"] == "missing"
    assert "No CV skill" in item["reason"]
