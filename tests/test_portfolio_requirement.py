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
