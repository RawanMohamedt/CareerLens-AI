from learning_advisor import extract_skill_names
from matching_engine import evaluate_skills_match, explain_skill_requirement, split_alternatives

REQ = "Portfolio of web or mobile product work"
SKILLS = ["Figma", "User research"]


def status(text, contact=None, req=REQ):
    return explain_skill_requirement(req, SKILLS, text, contact)["status"]


def test_requirement_with_or_inside_a_phrase_is_not_split():
    assert split_alternatives(REQ) == [REQ]
    assert split_alternatives("Experience with React or Vue") == ["Experience with React or Vue"]


def test_real_alternatives_are_still_split():
    assert split_alternatives("FastAPI or Django") == ["FastAPI", "Django"]
    assert split_alternatives("Figma OR Sketch OR Adobe XD") == ["Figma", "Sketch", "Adobe XD"]


def test_learning_panel_keeps_the_phrase_whole():
    assert extract_skill_names([REQ]) == [REQ]
    assert extract_skill_names(["FastAPI or Django", "UI/UX"]) == ["FastAPI", "Django", "UI/UX"]


def test_portfolio_label_in_header_matches():
    assert status("Jane Doe | Email | Portfolio | LinkedIn\nProjects\nShop app") == "matched"


def test_project_links_match():
    assert status("Projects\nBooking app\nView Project\nDashboard\nView Project") == "matched"


def test_extracted_portfolio_link_matches():
    assert status("Projects\nBooking app", {"portfolio": "https://www.behance.net/x"}) == "matched"


def test_other_phrasings():
    for req in ["Strong portfolio showing web or mobile product work", "Online portfolio", "Case studies"]:
        assert status("Portfolio | LinkedIn", req=req) == "matched"


def test_no_evidence_stays_missing():
    assert status("Jane Doe\nSkills\nFigma\nEducation\nBSc") == "missing"


def test_skill_that_only_mentions_portfolio_in_text_is_not_a_portfolio_requirement():
    out = evaluate_skills_match(SKILLS, ["Kubernetes"], full_cv_text="Portfolio link")
    assert out["missing_required_skills"] == ["Kubernetes"]


def test_or_after_a_verb_phrase_is_not_split():
    req = "Portfolio showing web or mobile product work"
    assert split_alternatives(req) == [req]
    assert extract_skill_names([req]) == [req]
    assert status("Portfolio | LinkedIn", req=req) == "matched"


def test_short_alternatives_with_two_words_still_split():
    assert split_alternatives("React Native or Flutter") == ["React Native", "Flutter"]
    assert extract_skill_names(["Adobe XD or Sketch"]) == ["Adobe XD", "Sketch"]


def test_jd_skill_order_is_stable_and_deduplicated():
    from job_description_analyzer import stable_order
    jd = "You will use Figma daily. Strong communication skills. Basic HTML."
    a = stable_order(["Basic HTML", "communication skills", "Figma", "figma"], jd)
    b = stable_order(["Figma", "Basic HTML", "figma", "communication skills"], jd)
    assert a == b == ["Figma", "communication skills", "Basic HTML"]


def test_analyzers_use_no_sampling(monkeypatch):
    import job_description_analyzer as jda
    seen = {}

    class FakeCompletions:
        def create(self, **kwargs):
            seen.update(kwargs)
            msg = type("M", (), {"content": '{"required_skills": ["Figma"]}'})
            return type("R", (), {"choices": [type("C", (), {"message": msg})]})

    class FakeGroq:
        def __init__(self, **kw):
            self.chat = type("Chat", (), {"completions": FakeCompletions()})

    monkeypatch.setenv("GROQ_API_KEY", "x")
    monkeypatch.setattr(jda, "Groq", FakeGroq)
    jda.analyze_with_groq("p")
    assert seen["temperature"] == 0 and seen["top_p"] == 1 and seen["seed"] == jda.SAMPLING_SEED
