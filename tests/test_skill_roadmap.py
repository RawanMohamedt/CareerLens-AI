import learning_advisor as la
import skill_roadmap as sr


def _match(missing=(), review=(), optional=(), matched=()):
    return {
        "job_title": "Backend Developer",
        "breakdown": {"skills": {
            "missing_required_skills": list(missing),
            "review_required_skills": list(review),
            "missing_optional_skills": list(optional),
            "matched_required_skills": list(matched),
            "matched_optional_skills": [],
        }},
        "skill_gaps": list(missing) + list(review),
        "missing_skills": [{"requirement": s} for s in list(missing) + list(review)],
    }


def test_priorities():
    gaps = {g["skill"]: g for g in sr.classify_gaps(_match(missing=["Docker"], review=["SQL"], optional=["Figma"]))}
    assert gaps["Docker"]["priority"] == "Critical"
    assert gaps["SQL"]["priority"] == "High"
    assert gaps["Figma"]["priority"] == "Optional"
    assert all(g["gap_explanation"] for g in gaps.values())


def test_related_known_skill_makes_it_medium():
    gaps = sr.classify_gaps(_match(missing=["Docker"], matched=["Kubernetes"]))
    assert gaps[0]["priority"] == "Medium"


def test_sorted_by_priority():
    order = [g["priority"] for g in sr.classify_gaps(_match(missing=["Docker"], review=["SQL"], optional=["Figma"]))]
    assert order == sorted(order, key=sr.PRIORITY_RANK.get)


def test_prerequisite_comes_first_and_is_listed():
    road = sr.build_roadmap(_match(missing=["Django", "Python"]))
    names = [s["skill"] for s in road["steps"]]
    assert names.index("Python") < names.index("Django")
    django = next(s for s in road["steps"] if s["skill"] == "Django")
    assert "python" in django["prerequisites"]


def test_known_prerequisite_not_listed():
    road = sr.build_roadmap(_match(missing=["Django"], matched=["Python"]))
    assert road["steps"][0]["prerequisites"] == []


def test_links_are_trusted_only():
    assert sr.validate_link(la.build_official_url("docs.docker.com"))
    assert not sr.validate_link("https://evil.example/docker")
    assert not sr.validate_link("http://docs.docker.com/get-started/")
    assert not sr.validate_link("https://docs.docker.com/other/path")
    name, url = sr.safe_link("Docker", "https://evil.example/x")
    assert url.startswith("https://www.google.com/search?q=")


def test_roadmap_totals_exclude_optional():
    road = sr.build_roadmap(_match(missing=["Docker"], optional=["Figma"]))
    assert road["required_hours"] == sr.DOMAIN_PLAN["docs.docker.com"][2]
    assert road["steps"][-1]["order"] == len(road["steps"])


def test_advisor_section_has_roadmap_and_old_fields(monkeypatch):
    monkeypatch.setattr(la, "ask_ai_for_resources", lambda *a, **k: [])
    section = la.build_advisor_section(_match(missing=["Docker"], review=["SQL"]))
    assert section["type"] == "recommendations"
    link = next(l for l in section["links"] if l["skill"] == "Docker")
    assert {"skill", "explanation", "name", "url", "priority", "gap_explanation"} <= set(link)
    assert section["roadmap"]["steps"]


def test_advisor_ignores_model_domain_outside_trusted_list(monkeypatch):
    monkeypatch.setattr(la, "ask_ai_for_resources",
                        lambda *a, **k: [{"skill": "Docker", "domain": "evil.example", "explanation": "x"}])
    section = la.build_advisor_section(_match(missing=["Docker"]))
    assert all(sr.validate_link(l["url"]) for l in section["links"])


def test_plain_list_input_still_works(monkeypatch):
    monkeypatch.setattr(la, "ask_ai_for_resources", lambda *a, **k: [])
    section = la.build_advisor_section(["Docker"])
    assert section["links"] and section["roadmap"] is None


def test_nothing_missing_is_encouragement(monkeypatch):
    monkeypatch.setattr(la, "ask_ai_for_resources", lambda *a, **k: [])
    assert la.build_advisor_section(_match())["type"] == "encouragement"
