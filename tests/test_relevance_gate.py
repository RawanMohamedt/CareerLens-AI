import json
from pathlib import Path

import pytest

import matching_engine as me

FIX = Path(__file__).parent / "fixtures"


def _load(name):
    return json.loads((FIX / name).read_text(encoding="utf-8"))


def _ungated(sub):
    return sum(sub[a] * me.WEIGHTS[a] for a in me.WEIGHTS) / sum(me.WEIGHTS.values())


def test_weights_and_thresholds_are_untouched():
    assert me.WEIGHTS == {"skills": 45, "responsibilities": 25, "experience": 20, "education": 10}
    assert (me.SKILL_MATCH_THRESHOLD, me.SKILL_REVIEW_THRESHOLD) == (0.72, 0.55)
    assert (me.RESPONSIBILITY_THRESHOLD, me.EDUCATION_FIELD_THRESHOLD) == (0.48, 0.40)
    assert me.ACCEPTANCE_THRESHOLD == 85


def test_gate_is_open_for_relevant_cvs():
    relevance, gate = me.relevance_gate(75, 38.3)
    assert relevance == pytest.approx(61.9, abs=0.1) and gate == 1.0
    assert me.relevance_gate(50, 50)[1] == 1.0


def test_gate_closes_with_low_relevance():
    relevance, gate = me.relevance_gate(25, 25)
    assert relevance == 25.0 and gate == 0.25
    assert me.relevance_gate(0, 0)[1] == 0.0


def test_gate_is_off_when_nothing_to_judge():
    assert me.relevance_gate(0, 0, has_skills=False, has_responsibilities=False) == (100.0, 1.0)


def test_relevant_cv_score_is_unchanged():
    m = me.match_cv_to_job(_load("uiux_cv_student.json"), _load("uiux_jd.json"))
    assert m["relevance"]["gate"] == 1.0
    assert m["overall_score"] == pytest.approx(round(_ungated(m["sub_scores"]), 2))


def test_unrelated_cv_scores_low():
    m = me.match_cv_to_job(_load("uiux_cv_student.json"), _load("backend_jd.json"))
    assert m["relevance"]["gate"] < 0.1
    assert m["overall_score"] < 25
    assert m["overall_score"] < _ungated(m["sub_scores"]) - 20
    assert m["status"] == "Rejected"


def test_weak_cv_for_its_own_field_scores_low():
    m = me.match_cv_to_job(_load("backend_cv_weak.json"), _load("backend_jd.json"))
    assert m["overall_score"] < 25


def test_result_is_repeatable():
    cv, jd = _load("uiux_cv_student.json"), _load("backend_jd.json")
    first = me.match_cv_to_job(cv, jd)
    again = me.match_cv_to_job(cv, jd)
    assert first["overall_score"] == again["overall_score"]
    assert first["relevance"] == again["relevance"]


def test_sub_scores_are_still_reported_ungated():
    m = me.match_cv_to_job(_load("uiux_cv_student.json"), _load("backend_jd.json"))
    assert m["sub_scores"]["experience"] == 100.0
