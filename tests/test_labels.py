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


def test_skill_columns_say_skills():
    html = ui.skills_html(["a"], [], [])
    assert "مهارات ناقصة" in html and "مهارات متطابقة" in html
