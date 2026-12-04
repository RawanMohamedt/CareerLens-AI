"""Experience years: month counting, open ranges, text entries, and which source wins.

Every test injects the reference date, so none of them depends on the day it runs.
"""

from datetime import date
import json

import pytest

from matching_engine import (
    compute_experience_years,
    compute_experience_years_details,
    match_cv_to_job,
)

TODAY = date(2026, 12, 1)


def years(dates, today=TODAY):
    return compute_experience_years([{"dates": dates}], today=today)


# ---- the month a job ends is counted -------------------------------------

@pytest.mark.parametrize("dates", ["Jan 2022 - Dec 2023", "01/2022 - 12/2023"])
def test_end_month_is_counted(dates):
    # Jan 2022 through Dec 2023 is 24 months, not 23.
    assert years(dates) == pytest.approx(2.0)


def test_four_month_job_is_four_months():
    assert years("Mar 2022 - Jun 2022") == pytest.approx(0.3)


def test_one_month_job_is_not_zero():
    assert years("Jun 2022 - Jun 2022") == pytest.approx(0.1)


def test_same_year_twice_is_read_as_that_year():
    assert years("2022 - 2022") == pytest.approx(1.0)


def test_year_only_range_is_unchanged():
    assert years("2020 - 2022") == pytest.approx(2.0)


# ---- open ranges: whole words only ---------------------------------------

@pytest.mark.parametrize("word", ["Present", "present", "Current", "current", "Now", "Ongoing", "to date"])
def test_open_range_words_run_to_today(word):
    # Jan 2025 to Dec 2026 is 23 months.
    assert years(f"Jan 2025 - {word}") == pytest.approx(1.9)


@pytest.mark.parametrize("dates", ["2020 - unknown", "2019 - knowledge of SQL", "2018 - unknown employer"])
def test_words_containing_now_are_not_open_ranges(dates):
    # A single year counts as that year; these must not run to today.
    assert years(dates) == pytest.approx(1.0)


def test_reference_date_is_injectable():
    assert years("Jan 2025 - Present", today=date(2025, 7, 1)) == pytest.approx(0.5)
    assert years("Jan 2025 - Present", today=date(2026, 1, 1)) == pytest.approx(1.0)


# ---- seasons --------------------------------------------------------------

@pytest.mark.parametrize("dates", ["Summer 2021", "Spring 2021", "Autumn 2021", "Fall 2021", "Winter 2021"])
def test_seasons_count_three_months(dates):
    # Documented assumption: a season is its three calendar months, not a full year.
    assert years(dates) == pytest.approx(0.2)


def test_plain_year_is_still_a_full_year():
    assert years("2021") == pytest.approx(1.0)


# ---- a single block of text ----------------------------------------------

def test_text_entry_is_read_from_the_line():
    assert compute_experience_years(
        ["Software Engineer, Acme (Jan 2019 - Dec 2021)"], today=TODAY
    ) == pytest.approx(3.0)


def test_section_text_lines_are_all_counted():
    items = [
        "Software Engineer, Acme (Jan 2019 - Dec 2021)",
        "Junior Developer, Beta (Feb 2022 - Present)",
    ]
    assert compute_experience_years(items, today=TODAY) == pytest.approx(7.8, abs=0.1)


def test_text_only_cv_is_not_zero_experience():
    cv = {
        "ai_extracted_info": {"skills": ["Python"]},
        "sections": {"experience": "Software Engineer, Acme (Jan 2019 - Dec 2021)"},
        "cleaned_text": "Python",
    }
    job = {"required_skills": ["Python"], "responsibilities": [], "education_requirements": [], "required_experience_years": 3}
    res = match_cv_to_job(cv, job)
    assert res["breakdown"]["experience"]["candidate_years"] == pytest.approx(3.0)
    assert res["sub_scores"]["experience"] == 100.0


# ---- overlaps are still merged -------------------------------------------

def test_overlaps_are_still_merged():
    assert compute_experience_years(
        [{"dates": "2019 - 2023"}, {"dates": "2021 - 2024"}], today=TODAY
    ) == pytest.approx(5.0)
    assert compute_experience_years(
        [{"dates": "2020-2021"}, {"dates": "2020-2021"}], today=TODAY
    ) == pytest.approx(1.0)


def test_adjacent_jobs_sharing_a_month_are_not_double_counted():
    items = [{"dates": "Jan 2020 - Jun 2020"}, {"dates": "Jun 2020 - Dec 2020"}]
    # Jan 2020 through Dec 2020 is one year, with June counted once.
    assert compute_experience_years(items, today=TODAY) == pytest.approx(1.0)


def test_two_current_jobs_are_one_span():
    items = [{"dates": "Jan 2024 - Present"}, {"dates": "Jun 2024 - Present"}]
    assert compute_experience_years(items, today=TODAY) == pytest.approx(2.9)


# ---- missing and invalid dates -------------------------------------------

@pytest.mark.parametrize("dates", [None, "", "n/a", "Present", "2022 - 2020"])
def test_unusable_dates_count_nothing(dates):
    assert years(dates) == 0.0


def test_a_date_that_names_a_year_but_cannot_be_read_is_reported():
    details = compute_experience_years_details([{"dates": "2022 - 2020"}], today=TODAY)
    assert details["years"] == 0.0
    assert details["unreadable_dates"] == ["2022 - 2020"]
    # Text with no year at all is simply not a date, not an unreadable one.
    assert compute_experience_years_details([{"dates": "n/a"}], today=TODAY)["unreadable_dates"] == []


# ---- which source wins ---------------------------------------------------

JOB = {
    "required_skills": ["Python"],
    "responsibilities": [],
    "education_requirements": [],
    "required_experience_years": 5,
}


def _cv(experience, ai_years=None):
    info = {"skills": ["Python"], "experience": experience}
    if ai_years is not None:
        info["total_experience_years"] = ai_years
    return {"ai_extracted_info": info, "cleaned_text": "Python developer"}


def test_dates_win_over_an_inaccurate_extractor_number():
    exp = [{"title": "Dev", "dates": "Jan 2020 - Dec 2024"}]
    with_ai = match_cv_to_job(_cv(exp, ai_years=10), JOB)["breakdown"]["experience"]
    without_ai = match_cv_to_job(_cv(exp), JOB)["breakdown"]["experience"]
    # The same CV gives the same answer whether or not the extractor guessed.
    assert with_ai["candidate_years"] == without_ai["candidate_years"] == pytest.approx(5.0)
    assert with_ai["score"] == without_ai["score"] == 100.0
    assert with_ai["experience_years_source"] == "dates"
    assert with_ai["extractor_years"] == 10.0
    # They disagree by five years, so the result says it is uncertain.
    assert with_ai["experience_uncertain"] is True
    assert without_ai["experience_uncertain"] is False


def test_extractor_number_is_used_when_no_dates_can_be_read():
    exp = match_cv_to_job(_cv([{"title": "Dev"}], ai_years=6), JOB)["breakdown"]["experience"]
    assert exp["candidate_years"] == 6.0
    assert exp["experience_years_source"] == "extractor"
    assert exp["experience_uncertain"] is True
    assert "no usable employment dates" in exp["details"]


def test_no_experience_at_all_is_not_flagged_uncertain():
    exp = match_cv_to_job(_cv([]), JOB)["breakdown"]["experience"]
    assert exp["candidate_years"] == 0.0
    assert exp["experience_years_source"] == "none"
    assert exp["experience_uncertain"] is False
    assert exp["experience_notes"] == []


def test_agreement_between_dates_and_extractor_is_not_flagged():
    exp = match_cv_to_job(_cv([{"dates": "Jan 2020 - Dec 2024"}], ai_years=5), JOB)["breakdown"]["experience"]
    assert exp["experience_uncertain"] is False
    assert exp["experience_notes"] == []


def test_unreadable_date_is_flagged_even_when_other_dates_work():
    exp = match_cv_to_job(_cv([{"dates": "Jan 2020 - Dec 2024"}, {"dates": "2022 - 2020"}]), JOB)["breakdown"]["experience"]
    assert exp["candidate_years"] == pytest.approx(5.0)
    assert exp["experience_uncertain"] is True
    assert any("could not be read" in note for note in exp["experience_notes"])


def test_exactly_five_calendar_years_meets_a_five_year_requirement():
    exp = match_cv_to_job(_cv([{"dates": "Jan 2020 - Dec 2024"}]), JOB)["breakdown"]["experience"]
    assert exp["candidate_years"] == pytest.approx(5.0)
    assert exp["score"] == 100.0


def test_new_result_keys_are_additive_and_serialisable():
    res = match_cv_to_job(_cv([{"dates": "Jan 2020 - Dec 2024"}]), JOB)
    exp = res["breakdown"]["experience"]
    assert {"score", "candidate_years", "required_years", "details"} <= set(exp)
    assert {
        "experience_years_source",
        "extractor_years",
        "experience_uncertain",
        "experience_notes",
    } <= set(exp)
    json.dumps(res)
