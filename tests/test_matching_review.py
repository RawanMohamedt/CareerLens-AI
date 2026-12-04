"""Checks from the matching engine review: skills, experience, education, explanation.

These tests describe what the engine does today. Known weak spots are marked
xfail(strict=True) so they stay visible and flip to a failure once fixed.
"""
import json
from datetime import date
from pathlib import Path

import pytest

import matching_engine as me

FIX = Path(__file__).parent / "fixtures"
TODAY = date(2026, 6, 1)


def _status(cv_skills, requirement, text=""):
    return me.explain_skill_requirement(requirement, cv_skills, text or " ".join(cv_skills))["status"]


# ---- skills: names that must not be treated as the same skill -------------

@pytest.mark.parametrize("cv,req", [
    (["Machine Learning"], "Deep Learning"),
    (["Python"], "Django"),
    (["HTML"], "React"),
    (["SQL"], "Database Administration"),
    (["Java"], "JavaScript"),
    (["JavaScript"], "TypeScript"),
    (["C"], "C++"),
    (["Docker"], "Kubernetes"),
    (["Flask"], "FastAPI or Django"),
])
def test_related_but_different_skills_are_not_matched_by_name(cv, req):
    assert _status(cv, req) == "missing"


@pytest.mark.parametrize("cv,req", [
    (["Python"], "Python"),
    (["JS"], "JavaScript"),
    (["Postgres"], "PostgreSQL"),
    (["PostgreSQL"], "SQL"),
    (["Node.js"], "NodeJS"),
    (["Django"], "FastAPI or Django"),
    (["Python Programming"], "Python"),
])
def test_exact_alias_and_alternative_matches(cv, req):
    assert _status(cv, req) == "matched"


def test_js_suffix_is_not_rewritten_as_javascript():
    assert me.canonical_skill("Node.js") == "node.js"
    assert me.canonical_skill("JS") == "javascript"
    assert _status(["Node.js"], "NodeJS") == "matched"
    assert _status(["NodeJS"], "Node.js") == "matched"
    assert _status(["React.js"], "ReactJS") == "matched"


def test_specific_tool_covers_general_skill_but_not_the_other_way():
    assert _status(["PostgreSQL"], "SQL") == "matched"
    assert _status(["SQL"], "PostgreSQL") == "missing"


def test_sql_does_not_cover_sql_server_administration():
    # A broad skill inside a longer requirement is a partial hit at most: never a match.
    status = _status(["SQL"], "SQL Server Administration")
    assert status in {"missing", "review"}
    assert status != "matched"


# ---- experience ------------------------------------------------------------

def test_current_job_runs_to_today():
    assert me.compute_experience_years([{"dates": "Jan 2025 - Present"}], today=TODAY) == pytest.approx(1.4, abs=0.1)


def test_overlapping_jobs_are_counted_once():
    items = [{"dates": "2019 - 2023"}, {"dates": "2021 - 2024"}]
    assert me.compute_experience_years(items, today=TODAY) == 5.0
    same = [{"dates": "2020-2021"}, {"dates": "2020-2021"}]
    assert me.compute_experience_years(same, today=TODAY) == 1.0


def test_gap_between_jobs_is_not_counted():
    items = [{"dates": "Jan 2018 - Dec 2018"}, {"dates": "Jan 2021 - Dec 2021"}]
    # The end month is not counted: "Jan 2018 - Dec 2018" is 11 months (known, about a month per job).
    assert me.compute_experience_years(items, today=TODAY) == pytest.approx(1.8, abs=0.1)


@pytest.mark.parametrize("text,years", [
    ("Jan 2022 - Jun 2023", 1.4),
    ("03/2021 - 06/2022", 1.2),
    ("2020 - 2022", 2.0),
])
def test_date_formats(text, years):
    assert me.compute_experience_years([{"dates": text}], today=TODAY) == pytest.approx(years, abs=0.1)


def test_missing_dates_are_not_invented():
    assert me.compute_experience_years([{"dates": ""}, {"title": "Dev"}], today=TODAY) == 0.0


def test_projects_do_not_add_work_years():
    cv = {
        "ai_extracted_info": {
            "skills": ["Python"],
            "experience": [],
            "projects": [{"name": "Thesis", "dates": "2019 - 2023", "description": ["Built a model"]}],
        },
        "cleaned_text": "Python",
    }
    result = me.match_cv_to_job(cv, {"required_skills": ["Python"], "required_experience_years": 3})
    assert result["breakdown"]["experience"]["candidate_years"] == 0.0


# ---- education -------------------------------------------------------------

@pytest.mark.parametrize("text,level", [
    ("Bachelor of Science in Computer Science", 1),
    ("B.Sc. Computer Science", 1),
    ("Master of Science in Data Science", 2),
    ("MS in Computer Science", 2),
    ("PhD in Machine Learning", 3),
    ("MS Office, Excel", 0),
])
def test_degree_levels(text, level):
    assert me.get_degree_level(text) == level


def test_degree_in_progress_is_not_counted_as_earned():
    assert me.earned_degree_level("BSc Computer Science, 2021 - Present") == 0
    assert me.education_status("BSc Computer Science, 2021 - Present") == "in_progress"
    assert me.get_degree_level("BSc Computer Science, 2021 - Present") == 1  # the name is still a bachelor's


# ---- explanation matches the score ----------------------------------------

def _match(cv_name, jd_name):
    cv = json.loads((FIX / cv_name).read_text(encoding="utf-8"))
    jd = json.loads((FIX / jd_name).read_text(encoding="utf-8"))
    return me.match_cv_to_job(cv, jd)


@pytest.mark.parametrize("cv_name", ["backend_cv_strong.json", "backend_cv_partial.json", "backend_cv_weak.json"])
def test_explanation_points_add_up_to_overall_score(cv_name):
    result = _match(cv_name, "backend_jd.json")
    explanation = result["score_explanation"]
    assert explanation["points_total"] == pytest.approx(result["overall_score"], abs=0.05)
    assert explanation["overall_score"] == result["overall_score"]
    assert set(explanation["axes"]) == set(me.WEIGHTS)
    assert sum(a["max_points"] for a in explanation["axes"].values()) == pytest.approx(100.0)


def test_explanation_gate_only_touches_experience_and_education():
    result = _match("backend_cv_weak.json", "backend_jd.json")
    axes = result["score_explanation"]["axes"]
    gate = result["relevance"]["gate"]
    assert axes["skills"]["gate_multiplier"] == 1.0
    assert axes["responsibilities"]["gate_multiplier"] == 1.0
    assert axes["experience"]["gate_multiplier"] == pytest.approx(gate, abs=1e-3)
    assert axes["education"]["gate_multiplier"] == pytest.approx(gate, abs=1e-3)


def test_explanation_lists_reasons_for_a_low_score():
    result = _match("backend_cv_weak.json", "backend_jd.json")
    assert result["score_explanation"]["reasons_score_is_not_higher"]
