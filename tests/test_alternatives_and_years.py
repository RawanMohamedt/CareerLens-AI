import json
from pathlib import Path

import pytest

import matching_engine as engine
from job_description_analyzer import merge_alternative_skills
from matching_engine import evaluate_experience_years_match, match_cv_to_job, parse_required_years

FIXTURES = Path(__file__).parent / "fixtures"
JD_TEXT = "Requirements: Python, FastAPI or Django, SQL databases, Docker. Knowledge of Git or GitHub."


@pytest.fixture(autouse=True)
def offline_similarity(monkeypatch):
    monkeypatch.setattr(engine, "load_model", lambda: None)


def test_split_alternatives_are_rejoined():
    split = ["Python", "FastAPI", "Django", "SQL databases", "Docker"]
    assert merge_alternative_skills(split, JD_TEXT) == ["Python", "FastAPI or Django", "SQL databases", "Docker"]


def test_chain_of_alternatives():
    assert merge_alternative_skills(["A", "B", "C"], "we need a or b or c") == ["A or B or C"]


def test_skills_not_written_as_alternatives_stay_separate():
    assert merge_alternative_skills(["Python", "Docker", "Django"], JD_TEXT) == ["Python", "Docker", "Django"]


def test_already_joined_and_bad_input_pass_through():
    assert merge_alternative_skills(["FastAPI or Django"], JD_TEXT) == ["FastAPI or Django"]
    assert merge_alternative_skills(None, JD_TEXT) is None
    assert merge_alternative_skills(["A"], None) == ["A"]


def _django_only_cv():
    return json.loads((FIXTURES / "backend_cv_partial.json").read_text(encoding="utf-8"))


def _jd(required):
    jd = json.loads((FIXTURES / "backend_jd.json").read_text(encoding="utf-8"))
    jd["required_skills"] = required
    return jd


def test_django_only_cv_is_not_penalised_for_the_alternative():
    split = match_cv_to_job(_django_only_cv(), _jd(["Python", "FastAPI", "Django", "SQL databases", "Docker"]))
    merged = match_cv_to_job(
        _django_only_cv(),
        _jd(merge_alternative_skills(["Python", "FastAPI", "Django", "SQL databases", "Docker"], JD_TEXT)),
    )
    assert "FastAPI" in split["breakdown"]["skills"]["missing_required_skills"]
    assert "FastAPI or Django" in merged["breakdown"]["skills"]["matched_required_skills"]
    assert merged["breakdown"]["skills"]["score"] > split["breakdown"]["skills"]["score"]


# ---- experience years ----------------------------------------------------

@pytest.mark.parametrize("value, expected", [(["0-2 years"], 0), (["1-3 years"], 1), (["0 to 2 years"], 0)])
def test_range_uses_its_minimum(value, expected):
    assert parse_required_years(value) == expected


def test_zero_required_years_scores_full_and_says_so():
    res = evaluate_experience_years_match(0.9, 0)
    assert res["score"] == 100.0
    assert res["required_years"] == 0


def test_ui_text_for_no_minimum_years():
    ui = pytest.importorskip("ui")
    text = ui._sub_detail("experience", {"candidate_years": 0.9, "required_years": 0.0})
    assert "أصل" not in text
    assert "أصل" in ui._sub_detail("experience", {"candidate_years": 0.9, "required_years": 2.0})
