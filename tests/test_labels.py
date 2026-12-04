import ui


def test_skills_summary_counts_each_group():
    assert ui.skills_summary(["a", "b", "c"], ["d", "e", "f"], []) == (
        "من 6 مهارة مطلوبة: 3 متطابقة، 3 تحتاج مراجعة، 0 ناقصة."
    )
    assert ui.skills_summary([], [], []) == ""


def test_responsibilities_summary_and_wording():
    block = {"matched_responsibilities": [{"responsibility": "x", "similarity": 0.79}],
             "missing_responsibilities": ["a", "b", "c", "d", "e", "f"]}
    assert ui.responsibilities_summary(block) == "1 من 7 مسؤولية مغطّاة في السيرة."
    html = ui.responsibilities_html(block)
    assert html.count("غير مغطّاة") == 6
    assert "ناقصة" not in html


def test_uncovered_responsibility_shows_its_similarity():
    block = {"matched_responsibilities": [],
             "missing_responsibilities": [{"responsibility": "a", "similarity": 0.32},
                                           {"responsibility": "b", "similarity": None},
                                           "c"]}
    html = ui.responsibilities_html(block)
    assert "غير مغطّاة · 32%" in html
    assert html.count("غير مغطّاة") == 3


def test_skill_columns_say_skills():
    html = ui.skills_html(["a"], [], [])
    assert "مهارات ناقصة" in html and "مهارات متطابقة" in html


def test_gate_note_is_silent_when_the_gate_is_open():
    assert ui.gate_note_html({"relevance": {"score": 61.9, "gate": 1.0}}) == ""
    assert ui.gate_note_html({}) == ""


def test_gate_note_explains_the_multiplier_with_numbers():
    html = ui.gate_note_html({"relevance": {"score": 24.85, "gate": 0.2471}})
    assert "24.9" in html and "0.247" in html and "24.7" in html
    assert "50" in html


def test_subscores_html_carries_the_gate_note():
    match = {
        "sub_scores": {"skills": 25.0, "responsibilities": 24.59, "experience": 100.0, "education": 65.21},
        "breakdown": {},
        "relevance": {"score": 24.85, "gate": 0.2471},
    }
    assert "cl-gate" in ui.subscores_html(match)
    open_gate = dict(match, relevance={"score": 61.89, "gate": 1.0})
    assert "cl-gate" not in ui.subscores_html(open_gate)
