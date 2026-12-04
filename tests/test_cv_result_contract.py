"""What analyze_cv hands to the matcher."""
import json

import pytest

import main
import matching_engine


@pytest.fixture(autouse=True)
def offline_similarity(monkeypatch):
    monkeypatch.setattr(matching_engine, "load_model", lambda: None)


def test_analyze_cv_returns_the_cleaned_text(monkeypatch, tmp_path):
    cv_file = tmp_path / "cv.txt"
    cv_file.write_text("raw", encoding="utf-8")

    monkeypatch.setattr(main, "extract_text", lambda path: "raw text")
    monkeypatch.setattr(main, "clean_cv_text_advanced", lambda text: "CLEANED TEXT")
    monkeypatch.setattr(main, "extract_contact_info", lambda text: {})
    monkeypatch.setattr(
        main, "extract_skills_and_entities",
        lambda text, custom_skills_list=None: {"skills": [], "entities": []},
    )
    monkeypatch.setattr(main, "parse_cv_sections", lambda text: {})
    monkeypatch.setattr(main, "extract_resume_with_ai", lambda text: {"skills": ["Figma"]})
    monkeypatch.setattr(main, "backfill_from_text", lambda ai, skills, text, sections: ai)

    result = main.analyze_cv(cv_file)
    assert result["cleaned_text"] == "CLEANED TEXT"
    assert result["ai_extraction_status"] == "success"
    json.dumps(result)  # the app writes this to outputs/ as JSON


def test_skill_named_only_in_the_cv_text_is_credited():
    """The CV-text rule must see the CV, not a re-serialised copy of the sections."""
    cv = {
        "cleaned_text": "Designer. Brought the product to WCAG 2.2 AA.",
        "sections": {},
        "ai_extracted_info": {"skills": ["Figma"], "experience": [], "projects": [], "education": []},
    }
    job = {"required_skills": ["WCAG"], "responsibilities": [], "education_requirements": []}
    result = matching_engine.match_cv_to_job(cv, job)
    assert result["breakdown"]["skills"]["matched_required_skills"] == ["WCAG"]

    without_text = dict(cv)
    without_text.pop("cleaned_text")
    assert matching_engine.match_cv_to_job(without_text, job)["breakdown"]["skills"][
        "matched_required_skills"
    ] == []
