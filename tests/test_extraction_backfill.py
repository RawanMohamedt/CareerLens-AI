import pytest

from extraction_backfill import backfill_from_text

pytest.importorskip("spacy")
from skill_extractor import extract_skills_and_entities  # noqa: E402
from cv_section_parser import parse_cv_sections  # noqa: E402


def run(ai_info, text):
    text_skills = extract_skills_and_entities(text)["skills"]
    return backfill_from_text(ai_info, text_skills, text, parse_cv_sections(text))


EMPTY = {"skills": [], "soft_skills": [], "certifications": []}

TOOLS_SECTION = """Summary
Designer.
Tools
Figma — Primary Tool
Sketch
Soft Skills
Problem Solving
Communication
Certifications
UI/UX Designer Track ، DEPI Jun 2025 – Dec 2025
Applied user-centered design principles and wireframing.
"""

SKILLS_TABLE = """Skills
| Tool | Level |
| Figma | Advanced |
| Adobe XD | Basic |
Soft Skills
Teamwork, Communication
"""

SUMMARY_LINE = """Summary
Student who designs mobile apps in Figma and runs usability testing.
"""

CERT_LINE = """Certifications
Google UX Design Certificate, Coursera 2024
Meta Front-End Developer Certificate
"""


def test_tools_section_with_dash():
    out = run(dict(EMPTY), TOOLS_SECTION)
    assert "Figma" in out["skills"] and "Sketch" in out["skills"]
    assert {"Problem Solving", "Communication"} <= set(out["soft_skills"])
    assert [c["name"] for c in out["certifications"]] == ["UI/UX Designer Track ، DEPI Jun 2025 – Dec 2025"]


def test_skills_table():
    out = run(dict(EMPTY), SKILLS_TABLE)
    assert {"Figma", "Adobe XD"} <= set(out["skills"])
    assert {"Teamwork", "Communication"} <= set(out["soft_skills"])


def test_skill_named_only_in_summary():
    out = run(dict(EMPTY), SUMMARY_LINE)
    assert "Figma" in out["skills"]
    assert "Usability Testing" in out["skills"]


def test_certification_lines():
    out = run(dict(EMPTY), CERT_LINE)
    assert len(out["certifications"]) == 2


def test_model_result_is_kept_and_not_duplicated():
    ai = {
        "skills": ["Figma", "Typography"],
        "soft_skills": ["Communication"],
        "certifications": [{"name": "UX Track", "issuer": "DEPI", "date": None}],
    }
    out = run(ai, TOOLS_SECTION)
    assert out["skills"].count("Figma") == 1
    assert out["soft_skills"].count("Communication") == 1
    assert out["certifications"] == ai["certifications"]  # model's own list wins
    assert "Figma" not in out["added_from_text"]["skills"]
    assert "Sketch" in out["added_from_text"]["skills"]


def test_skill_the_text_does_not_contain_is_not_invented():
    out = run(dict(EMPTY), SUMMARY_LINE)
    assert "Docker" not in out["skills"]
    assert "Leadership" not in out["soft_skills"]


def test_input_is_not_mutated_and_failure_passes_through():
    ai = {"skills": [], "soft_skills": []}
    run(ai, TOOLS_SECTION)
    assert ai == {"skills": [], "soft_skills": []}
    assert backfill_from_text(None, ["Figma"], "Figma", {}) is None


def test_links_after_certifications_are_not_certifications():
    text = CERT_LINE + "Embedded Links:\nhttps://www.example.com/profile\n"
    out = run(dict(EMPTY), text)
    assert len(out["certifications"]) == 2
