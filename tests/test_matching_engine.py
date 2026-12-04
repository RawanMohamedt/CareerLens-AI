import copy
import json
from datetime import date
from pathlib import Path

import pytest

import matching_engine as engine
from matching_engine import (
    compute_experience_years,
    expand_entry_texts,
    match_cv_to_job,
    normalize_job_requirements,
    parse_required_years,
)

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def offline_similarity(monkeypatch):
    """Use the token-overlap fallback so results do not depend on the embedding model."""
    monkeypatch.setattr(engine, "load_model", lambda: None)


@pytest.fixture
def cv():
    return json.loads((FIXTURES / "junior_cv.json").read_text(encoding="utf-8"))


@pytest.fixture
def jd():
    return json.loads((FIXTURES / "senior_jd.json").read_text(encoding="utf-8"))


# ---- job requirement contract -------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        (["5+ years of product design experience"], 5),
        (["0-2 years"], 0),
        (["2-4 years of experience"], 2),
        (["At least 3 years in UX", "5 years overall"], 5),
        (["Strong portfolio"], 0),
        ([], 0),
        (None, 0),
        (4, 4),
    ],
)
def test_parse_required_years(value, expected):
    assert parse_required_years(value) == expected


def test_normalize_maps_analyzer_keys(jd):
    job = normalize_job_requirements(jd)
    assert job["optional_skills"] == ["HTML", "Motion Design"]
    assert job["required_experience_years"] == 5


def test_normalize_keeps_engine_keys():
    job = normalize_job_requirements(
        {"optional_skills": ["Sketch"], "required_experience_years": 3, "preferred_skills": ["x"]}
    )
    assert job["optional_skills"] == ["Sketch"]
    assert job["required_experience_years"] == 3


# ---- CV helpers ---------------------------------------------------------

def test_experience_years_from_dates():
    today = date(2026, 12, 1)
    items = [
        {"dates": "Jan 2022 - Dec 2023"},
        {"dates": "Mar 2024 - Present"},
    ]
    # 24 months + 33 months = 57 months: the month a job ends now counts.
    assert compute_experience_years(items, today=today) == pytest.approx(4.8, abs=0.05)


def test_overlapping_jobs_not_double_counted():
    items = [{"dates": "Jan 2022 - Jan 2023"}, {"dates": "Jun 2022 - Jan 2023"}]
    # One merged span, Jan 2022 through Jan 2023: 13 months.
    assert compute_experience_years(items, today=date(2026, 1, 1)) == pytest.approx(1.1)


def test_experience_years_without_dates_is_zero():
    assert compute_experience_years([{"title": "x", "dates": None}]) == 0.0


def test_expand_entry_texts_splits_bullets():
    items = [{"title": "Intern", "description": ["Did A", "Did B"]}, {"name": "P", "description": []}]
    assert expand_entry_texts(items) == ["Did A", "Did B", "P"]


# ---- full match ---------------------------------------------------------

def test_junior_cv_vs_senior_jd_triggers_seniority_warning(cv, jd):
    result = match_cv_to_job(cv, jd)
    assert result["seniority_warning"] is not None
    assert "5" in result["seniority_warning"]
    assert result["status"] == "Not Accepted (Seniority / Skill Gap)"


def test_experience_axis_is_scored(cv, jd):
    result = match_cv_to_job(cv, jd)
    breakdown = result["breakdown"]["experience"]
    assert breakdown["required_years"] == 5
    assert breakdown["candidate_years"] == pytest.approx(0.2, abs=0.05)
    assert result["sub_scores"]["experience"] == pytest.approx(4.0, abs=1.0)


def test_zero_years_cv_triggers_warning(cv, jd):
    cv = copy.deepcopy(cv)
    cv["ai_extracted_info"]["experience"] = []
    result = match_cv_to_job(cv, jd)
    assert result["breakdown"]["experience"]["candidate_years"] == 0
    assert result["sub_scores"]["experience"] == 0
    assert result["seniority_warning"]


def test_senior_cv_has_no_warning(cv, jd):
    cv = copy.deepcopy(cv)
    cv["ai_extracted_info"]["experience"][0]["dates"] = "Jan 2018 - Dec 2025"
    result = match_cv_to_job(cv, jd)
    assert result["seniority_warning"] is None
    assert result["sub_scores"]["experience"] == 100


def test_optional_skill_bonus_applies(cv, jd):
    result = match_cv_to_job(cv, jd)
    skills = result["breakdown"]["skills"]
    assert skills["matched_optional_skills"] == ["HTML"]
    assert skills["missing_optional_skills"] == ["Motion Design"]


def test_required_skill_sub_score(cv, jd):
    skills = match_cv_to_job(cv, jd)["breakdown"]["skills"]
    # Figma, Prototyping, User Research matched; Design Systems, WCAG missing.
    # 3/5 required = 60, plus half of the 10 point optional bonus = 65.
    assert skills["score"] == 65.0
    assert set(skills["missing_required_skills"]) == {"Design Systems", "Accessibility (WCAG)"}


def test_cv_experience_bullets_are_used_for_responsibilities(cv, jd):
    cv_no_exp = copy.deepcopy(cv)
    cv_no_exp["ai_extracted_info"]["experience"] = []
    with_exp = match_cv_to_job(cv, jd)["sub_scores"]["responsibilities"]
    without_exp = match_cv_to_job(cv_no_exp, jd)["sub_scores"]["responsibilities"]
    assert with_exp > without_exp


def test_uncovered_responsibility_carries_its_similarity():
    result = engine.evaluate_responsibilities_match(
        ["Built data dashboards with Python and SQL"],
        [],
        ["Design responsive layouts for web and mobile in Figma"],
    )
    assert result["matched_responsibilities"] == []
    (item,) = result["missing_responsibilities"]
    assert item["responsibility"] == "Design responsive layouts for web and mobile in Figma"
    assert item["similarity"] is not None
    assert item["similarity"] < engine.RESPONSIBILITY_THRESHOLD


def test_covered_responsibility_keeps_its_similarity():
    text = "Design responsive layouts for web and mobile"
    result = engine.evaluate_responsibilities_match([text], [], [text])
    (item,) = result["matched_responsibilities"]
    assert item["similarity"] >= engine.RESPONSIBILITY_THRESHOLD
    assert result["missing_responsibilities"] == []


def test_overall_score_uses_weights(cv, jd):
    result = match_cv_to_job(cv, jd)
    s = result["sub_scores"]
    expected = (s["skills"] * 45 + s["responsibilities"] * 25 + s["experience"] * 20 + s["education"] * 10) / 100
    assert result["overall_score"] == pytest.approx(expected, abs=0.01)
    assert sum(engine.WEIGHTS.values()) == 100


def test_evaluation_coverage_reflects_missing_job_info(cv, jd):
    assert match_cv_to_job(cv, jd)["evaluation_coverage"] == "100%"
    sparse = {k: v for k, v in jd.items() if k not in ("experience_requirements", "education_requirements")}
    assert match_cv_to_job(cv, sparse)["evaluation_coverage"] == "70%"
