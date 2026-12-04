import json
from pathlib import Path

import pytest

import matching_engine as engine
from matching_engine import (
    canonical_skill,
    evaluate_skills_match,
    explain_skill_requirement,
    match_cv_to_job,
    parse_compound_requirement,
)

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def offline_similarity(monkeypatch):
    monkeypatch.setattr(engine, "load_model", lambda: None)


def student_result():
    cv = json.loads((FIXTURES / "uiux_cv_student.json").read_text(encoding="utf-8"))
    jd = json.loads((FIXTURES / "uiux_jd.json").read_text(encoding="utf-8"))
    return match_cv_to_job(cv, jd)


def by_requirement(result):
    return {x["requirement"]: x for x in result["breakdown"]["skills"]["skill_explanations"]}


# ---- parsing --------------------------------------------------------------

def test_parse_parenthetical_and_colon_forms():
    assert parse_compound_requirement("Figma (auto layout, components, variants)") == (
        "Figma",
        ["auto layout", "components", "variants"],
    )
    assert parse_compound_requirement("Expert in Figma: components, variants, and prototyping") == (
        "Expert in Figma",
        ["components", "variants", "prototyping"],
    )


@pytest.mark.parametrize("text", ["Figma", "Accessibility (WCAG)", "Support Arabic and English (RTL and LTR) versions"])
def test_plain_or_single_qualifier_is_not_compound(text):
    assert parse_compound_requirement(text) is None


# ---- head skill + qualifiers ---------------------------------------------

def test_head_skill_in_cv_is_never_a_full_miss():
    res = explain_skill_requirement("Figma (auto layout, components, variants)", ["Figma"])
    assert res["status"] == "review"  # head known, no detail verified: partial
    assert res["matched_with"] == "Figma"
    assert res["parts"] == {"found": [], "missing": ["auto layout", "components", "variants"]}
    assert "Partial" in res["reason"]


def test_head_and_most_qualifiers_is_a_match():
    cv = ["Figma", "Auto Layout", "Components", "Variants"]
    res = explain_skill_requirement("Figma (auto layout, components, variants)", cv)
    assert res["status"] == "matched"
    assert res["parts"]["missing"] == []


def test_plural_qualifier_matches_singular_cv_term():
    res = explain_skill_requirement("Figma (components, variants)", ["Figma", "Component", "Variant"])
    assert res["status"] == "matched"


def test_nothing_found_is_missing():
    res = explain_skill_requirement("Figma (auto layout, components, variants)", ["Excel"])
    assert res["status"] == "missing"
    assert res["parts"] is not None or res["matched_with"] is None


def test_partial_names_found_and_missing_parts():
    res = explain_skill_requirement(
        "Design principles (typography, color, spacing, accessibility)",
        ["Typography", "Layout and Spacing"],
    )
    assert res["status"] == "review"
    assert res["parts"]["found"] == ["typography", "spacing"]
    assert res["parts"]["missing"] == ["color", "accessibility"]


# ---- soft skills and phrase variants -------------------------------------

@pytest.mark.parametrize(
    "cv_skill, requirement",
    [
        ("Communication", "Communication skills"),
        ("Communication Skills", "Communication"),
        ("Communication", "Good communication skills"),
        ("Attention to Detail", "Attention to detail"),
        ("User Research", "Basic knowledge of user research"),
        ("Problem Solving", "Strong problem solving skills"),
    ],
)
def test_soft_skill_variants_match(cv_skill, requirement):
    assert explain_skill_requirement(requirement, [cv_skill])["status"] == "matched"


def test_canonical_strips_skills_and_lead_in():
    assert canonical_skill("Good communication skills") == "communication"
    assert canonical_skill("Solid Figma skills") == "figma"


def test_different_soft_skills_stay_different():
    assert explain_skill_requirement("Communication skills", ["Teamwork"])["status"] == "missing"


# ---- CV shaped like a student designer ----------------------------------

def test_soft_skills_field_counts_as_cv_skills():
    res = match_cv_to_job(
        {"ai_extracted_info": {"skills": ["Figma"], "soft_skills": ["Communication"]}},
        {"required_skills": ["Communication skills"]},
    )
    assert res["breakdown"]["skills"]["matched_required_skills"] == ["Communication skills"]


def test_student_cv_breakdown():
    res = student_result()
    skills = res["breakdown"]["skills"]
    assert set(skills["matched_required_skills"]) == {
        "User research", "Usability testing", "Communication skills", "Attention to detail",
        "Strong portfolio showing web or mobile product work",
    }
    assert set(skills["review_required_skills"]) == {
        "Figma (auto layout, components, variants)",
        "Design principles (typography, color, spacing, accessibility)",
    }
    assert set(skills["missing_required_skills"]) == {
        "Support Arabic and English (RTL and LTR) versions",
    }
    figma = by_requirement(res)["Figma (auto layout, components, variants)"]
    assert figma["matched_with"] == "Figma"
    assert figma["parts"]["found"] == ["components"]
    assert res["sub_scores"]["skills"] == 75.0
