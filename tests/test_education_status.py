"""Education status: a degree still being studied must not count as finished.

The CV schema has no status field, so "still studying" lives only in the dates
("2021 - Present"). Those dates used to be dropped before the degree level was
decided, which gave an unfinished degree the full credit of a finished one.
"""

from datetime import date

import pytest

import matching_engine as engine
from matching_engine import (
    EDUCATION_COMPLETED,
    EDUCATION_EXPECTED,
    EDUCATION_IN_PROGRESS,
    EDUCATION_UNKNOWN,
    degree_credit_for_entry,
    earned_degree_level,
    education_status,
    evaluate_education_match,
)

BACHELOR = "Bachelor's degree in Computer Science"
THIS_YEAR = date.today().year
NEXT_YEAR = THIS_YEAR + 1
PAST = THIS_YEAR - 3


# ---- completed ------------------------------------------------------------

@pytest.mark.parametrize(
    "entry",
    [
        "BSc Computer Science, 2018 - 2022",
        "Bachelor of Science in Computer Science (2015-2019)",
        "BSc Computer Science, graduated 2022",
        "MSc Data Science, 2019 - 2021",
        "بكالوريوس هندسة الحاسبات، 2016 - 2020",
        "BSc Computer Science, 2020 - 2021, GPA 3.8",
    ],
)
def test_finished_degrees_are_completed(entry):
    assert education_status(entry) == EDUCATION_COMPLETED


def test_completed_degrees_keep_their_level():
    assert earned_degree_level("BSc Computer Science, 2018 - 2022") == 1
    assert earned_degree_level("MSc Data Science, 2019 - 2021") == 2
    assert earned_degree_level("PhD Physics, 2014 - 2018") == 3
    assert earned_degree_level("بكالوريوس هندسة الحاسبات، 2016 - 2020") == 1


# ---- in progress ----------------------------------------------------------

@pytest.mark.parametrize(
    "entry",
    [
        "BSc Computer Science, 2021 - Present",
        "MSc Data Science, 2024 - ongoing",
        "BSc Computer Science (in progress)",
        "PhD Physics, current student",
        "BSc Computer Science, 2021 - present",
        "بكالوريوس هندسة الحاسبات، 2021 - حتى الآن",
    ],
)
def test_unfinished_degrees_are_in_progress(entry):
    assert education_status(entry) == EDUCATION_IN_PROGRESS
    assert earned_degree_level(entry) == 0


def test_in_progress_is_not_earned_even_with_a_past_start():
    assert earned_degree_level("BSc Computer Science, 2019 - Present") == 0


# ---- expected -------------------------------------------------------------

@pytest.mark.parametrize(
    "entry",
    [
        "BSc Computer Science, Expected 2027",
        "BSc Computer Science, anticipated graduation 2028",
        "MSc Data Science, graduating next year",
        f"BSc Computer Science, {PAST} - {NEXT_YEAR}",
    ],
)
def test_degrees_that_have_not_finished_are_expected(entry):
    assert education_status(entry) == EDUCATION_EXPECTED
    assert earned_degree_level(entry) == 0


def test_end_year_decides_against_a_fixed_today():
    assert education_status("BSc Computer Science, 2023 - 2025", today=date(2024, 1, 1)) == EDUCATION_EXPECTED
    assert education_status("BSc Computer Science, 2023 - 2025", today=date(2026, 1, 1)) == EDUCATION_COMPLETED


# ---- unknown --------------------------------------------------------------

@pytest.mark.parametrize("entry", ["Bachelor of Computer Science", "BSc Computer Science", "", None])
def test_a_degree_without_dates_is_unknown(entry):
    assert education_status(entry) == EDUCATION_UNKNOWN


def test_unknown_status_earns_no_confirmed_level():
    # Nothing on the line says the degree was awarded, so no level is confirmed.
    assert earned_degree_level("Bachelor of Computer Science") == 0


def test_unknown_degree_earns_half_credit_not_full():
    result = evaluate_education_match([{"degree": "Bachelor of Computer Science"}], [BACHELOR])
    assert result["candidate_education_status"] == EDUCATION_UNKNOWN
    assert result["candidate_education_uncertain"] is True
    assert result["named_degree_level"] == 1
    assert result["detected_candidate_degree_level"] == 0
    # Halfway between a finished bachelor's degree (100) and no degree (75).
    assert result["degree_level_match_score"] == 87.5


def test_unknown_credit_sits_between_completed_and_in_progress():
    completed = evaluate_education_match([{"degree": "BSc Computer Science", "dates": "2018 - 2022"}], [BACHELOR])
    unknown = evaluate_education_match([{"degree": "BSc Computer Science"}], [BACHELOR])
    in_progress = evaluate_education_match(
        [{"degree": "BSc Computer Science", "dates": "2021 - Present"}], [BACHELOR]
    )
    assert in_progress["degree_level_match_score"] < unknown["degree_level_match_score"]
    assert unknown["degree_level_match_score"] < completed["degree_level_match_score"]
    assert unknown["candidate_education_uncertain"] is True
    assert completed["candidate_education_uncertain"] is False
    assert in_progress["candidate_education_uncertain"] is False


@pytest.mark.parametrize(
    "entry, requirement, credit",
    [
        # requirement is a bachelor's degree (level 1)
        ("BSc Computer Science", BACHELOR, 87.5),                 # (100 + 75) / 2
        ("MSc Data Science", BACHELOR, 87.5),                     # (100 + 75) / 2
        ("Diploma in Design", BACHELOR, 75.0),                    # (75 + 75) / 2
        # requirement is a master's degree (level 2)
        ("MSc Data Science", "Master's degree in Data Science", 75.0),      # (100 + 50) / 2
        ("BSc Computer Science", "Master's degree in Data Science", 62.5),  # (75 + 50) / 2
    ],
)
def test_unknown_credit_is_halfway_between_named_and_no_degree(entry, requirement, credit):
    result = evaluate_education_match([{"degree": entry}], [requirement])
    assert result["candidate_education_status"] == EDUCATION_UNKNOWN
    assert result["degree_level_match_score"] == credit


def test_uncertain_result_says_why():
    result = evaluate_education_match([{"degree": "BSc Computer Science"}], [BACHELOR])
    assert "status unknown" in result["details"]
    completed = evaluate_education_match([{"degree": "BSc Computer Science", "dates": "2018 - 2022"}], [BACHELOR])
    assert "status unknown" not in completed["details"]


# ---- dict entries: the dates live outside clean_text ----------------------

def test_dict_entry_with_present_dates_is_not_earned():
    entry = {"degree": "BSc Computer Science", "institution": "Cairo University", "dates": "2021 - Present"}
    assert education_status(entry) == EDUCATION_IN_PROGRESS
    assert earned_degree_level(entry) == 0


def test_dict_entry_with_finished_dates_is_earned():
    entry = {"degree": "BSc Computer Science", "institution": "Cairo University", "dates": "2018 - 2022"}
    assert education_status(entry) == EDUCATION_COMPLETED
    assert earned_degree_level(entry) == 1


def test_dict_entry_without_dates_is_unknown_and_earns_half_credit():
    entry = {"degree": "BSc Computer Science", "institution": "Cairo University"}
    assert education_status(entry) == EDUCATION_UNKNOWN
    assert earned_degree_level(entry) == 0
    assert degree_credit_for_entry(entry, 1) == 87.5


def test_explicit_status_key_is_read():
    assert education_status({"degree": "MSc Data Science", "status": "in progress"}) == EDUCATION_IN_PROGRESS
    assert education_status({"degree": "MSc Data Science", "status": "completed"}) == EDUCATION_COMPLETED
    assert earned_degree_level({"degree": "MSc Data Science", "status": "in progress"}) == 0


def test_master_in_progress_does_not_hide_a_finished_bachelor():
    entries = [
        {"degree": "MSc Data Science", "dates": "2024 - Present"},
        {"degree": "BSc Computer Science", "dates": "2018 - 2022"},
    ]
    assert max(earned_degree_level(e) for e in entries) == 1


# ---- no false positives ---------------------------------------------------

@pytest.mark.parametrize("line", ["MS Office", "Diploma in Design", "MS Project"])
def test_software_and_diplomas_stay_level_zero(line):
    assert earned_degree_level(line) == 0


def test_the_word_knowledge_is_not_read_as_now():
    line = "Bachelor of Computer Science, strong knowledge of Java"
    assert education_status(line) == EDUCATION_UNKNOWN
    assert degree_credit_for_entry(line, 1) == 87.5


# ---- the score path -------------------------------------------------------

def test_in_progress_bachelor_scores_like_no_degree():
    result = evaluate_education_match(
        [{"degree": "BSc Computer Science", "dates": "2021 - Present"}], [BACHELOR]
    )
    assert result["detected_candidate_degree_level"] == 0
    assert result["candidate_education_status"] == EDUCATION_IN_PROGRESS
    assert result["degree_level_match_score"] == 75.0


def test_completed_bachelor_scores_full_degree_credit():
    result = evaluate_education_match(
        [{"degree": "BSc Computer Science", "dates": "2018 - 2022"}], [BACHELOR]
    )
    assert result["detected_candidate_degree_level"] == 1
    assert result["candidate_education_status"] == EDUCATION_COMPLETED
    assert result["degree_level_match_score"] == 100.0


def test_highest_degree_status_is_reported_with_the_earned_level():
    entries = [
        {"degree": "MSc Data Science", "dates": "2024 - Present"},
        {"degree": "BSc Computer Science", "dates": "2018 - 2022"},
    ]
    result = evaluate_education_match(entries, [BACHELOR])
    assert result["detected_candidate_degree_level"] == 1
    assert result["candidate_education_status"] == EDUCATION_IN_PROGRESS


def test_no_education_details_is_unknown_status():
    result = evaluate_education_match([], [BACHELOR])
    assert result["candidate_education_status"] == EDUCATION_UNKNOWN
    assert result["score"] == 50.0


def test_no_requirements_still_reports_status():
    result = evaluate_education_match([{"degree": "BSc Computer Science", "dates": "2021 - Present"}], [])
    assert result["score"] == 100.0
    assert result["candidate_education_status"] == EDUCATION_IN_PROGRESS
    assert result["detected_candidate_degree_level"] == 0


def test_education_result_keys_are_unchanged_and_one_is_added():
    result = evaluate_education_match(["BSc Computer Science, 2018 - 2022"], [BACHELOR])
    assert set(result) == {
        "score",
        "detected_candidate_degree_level",
        "named_degree_level",
        "candidate_education_status",
        "candidate_education_uncertain",
        "degree_level_match_score",
        "field_match_score",
        "details",
    }
