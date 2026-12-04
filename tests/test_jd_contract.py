from pathlib import Path

import pytest

import job_description_analyzer as jda
from jd_structure import parse_job_structure

TEXT = (Path(__file__).parent / "fixtures" / "uiux_jd_text.txt").read_text(encoding="utf-8")


@pytest.fixture(autouse=True)
def _fresh_cache():
    jda.jd_cache_clear()
    yield
    jda.jd_cache_clear()


def test_lists_are_read_from_the_text():
    s = parse_job_structure(TEXT)
    assert s["required_skills"][:2] == [
        "Strong portfolio showing web or mobile product work",
        "Solid Figma skills: auto layout, components, variants",
    ]
    assert "Good communication skills" in s["required_skills"] and "attention to detail" in s["required_skills"]
    assert s["experience_requirements"] == ["0-2 years of experience in UI/UX design"]
    assert len(s["responsibilities"]) == 7
    assert s["preferred_skills"] == ["Arabic RTL design", "prototyping in Figma", "basic HTML and CSS"]
    assert s["education_requirements"][0].startswith("Bachelor's degree")


def test_layouts_give_the_same_lists():
    bullets = TEXT.replace("- ", "\u2022 ")
    numbered = "\n".join(
        f"{i}. {l[2:]}" if l.startswith("- ") else l for i, l in enumerate(TEXT.splitlines(), 1)
    )
    colon = TEXT.replace("\nRequirements\n", "\nRequirements:\n").replace("\nResponsibilities\n", "\nResponsibilities:\n")
    base = parse_job_structure(TEXT)
    for variant in (bullets, numbered, colon):
        got = parse_job_structure(variant)
        assert got["required_skills"] == base["required_skills"]
        assert got["responsibilities"] == base["responsibilities"]


def test_no_headings_means_no_lists():
    assert parse_job_structure("We need a designer who knows Figma and cares about detail.") == {
        k: [] for k in ("required_skills", "preferred_skills", "responsibilities",
                        "experience_requirements", "education_requirements")}


def test_nothing_is_invented():
    s = parse_job_structure(TEXT)
    text = TEXT.lower()
    for item in s["required_skills"] + s["responsibilities"]:
        assert item.lower() in text


def test_model_rewording_does_not_change_the_lists(monkeypatch):
    answers = iter([
        {"job_title": "UI/UX Designer", "required_skills": ["Figma", "Portfolio"], "provider": "A"},
        {"job_title": "Junior UI/UX Designer", "required_skills": ["Solid Figma", "x", "y", "z"], "provider": "B"},
    ])
    monkeypatch.setattr(jda, "_analyze_with_model", lambda text: next(answers))
    a, b = jda.analyze_job_description(TEXT), jda.analyze_job_description(TEXT)
    assert a["required_skills"] == b["required_skills"] and a["responsibilities"] == b["responsibilities"]
    assert a["lists_source"] == "text"


def test_model_failure_still_gives_lists_from_text(monkeypatch):
    def boom(text):
        raise RuntimeError("down")
    monkeypatch.setattr(jda, "_analyze_with_model", boom)
    out = jda.analyze_job_description(TEXT)
    assert out["required_skills"] and out["job_title"] == "Junior UI/UX Designer"


def test_text_without_headings_uses_the_model(monkeypatch):
    monkeypatch.setattr(jda, "_analyze_with_model", lambda t: {"required_skills": ["Figma"], "provider": "A"})
    out = jda.analyze_job_description("We need a designer who knows Figma.")
    assert out["required_skills"] == ["Figma"] and out["lists_source"] == "model"


def test_cache_returns_the_same_analysis_and_counts(monkeypatch):
    calls = []

    def fake(text):
        calls.append(text)
        return {"job_title": f"run{len(calls)}", "provider": "A"}

    jda.jd_cache_clear()
    monkeypatch.setattr(jda, "_analyze_with_model", fake)
    first = jda.analyze_job_description(TEXT)
    again = jda.analyze_job_description("  " + TEXT.upper().replace("\n", "\n\n") + " ")
    assert len(calls) == 1
    assert first["cache"] == "miss" and again["cache"] == "hit"
    assert first["job_title"] == again["job_title"] == "run1"
    assert first["required_skills"] == again["required_skills"]
    info = jda.jd_cache_info()
    assert info["hits"] == 1 and info["misses"] == 1 and info["size"] == 1


def test_cache_returns_copies_and_skips_failures(monkeypatch):
    jda.jd_cache_clear()
    monkeypatch.setattr(jda, "_analyze_with_model", lambda t: {"provider": "A"})
    a = jda.analyze_job_description(TEXT)
    a["required_skills"].append("changed")
    assert "changed" not in jda.analyze_job_description(TEXT)["required_skills"]

    jda.jd_cache_clear()
    def boom(t):
        raise RuntimeError("down")
    monkeypatch.setattr(jda, "_analyze_with_model", boom)
    with pytest.raises(RuntimeError):
        jda.analyze_job_description("We need someone.")
    assert jda.jd_cache_info()["size"] == 0


def test_cache_is_bounded(monkeypatch):
    jda.jd_cache_clear()
    monkeypatch.setattr(jda, "CACHE_MAX_ENTRIES", 2)
    monkeypatch.setattr(jda, "_analyze_with_model", lambda t: {"provider": "A"})
    for i in range(4):
        jda.analyze_job_description(TEXT + f"\n- Extra requirement number {i}")
    assert jda.jd_cache_info()["size"] == 2
