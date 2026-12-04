"""Degree level detection, including the ways a degree is actually written.

"B.Sc." and "B.S." used to be read as no degree at all, which cost the education
axis a quarter of its degree credit. "MS Office" was read as a master's degree.
"""
import pytest

from matching_engine import evaluate_education_match, get_degree_level

BACHELOR = "Bachelor's degree in Computer Science"


@pytest.mark.parametrize(
    "degree",
    [
        "B.Sc. in Computer Science",
        "B.S. Computer Science",
        "BSc Computer Science",
        "Bachelor of Computer Science",
        "BS Computer Science",
        "Faculty of Computers and Information",
        "Bachelor of Science in Information Systems",
    ],
)
def test_bachelor_forms_are_level_one(degree):
    assert get_degree_level(degree) == 1


@pytest.mark.parametrize(
    "degree, level",
    [
        ("M.Sc. Data Science", 2),
        ("MS in Computer Science", 2),
        ("MA in UX Design", 2),
        ("MBA", 2),
        ("Master of Science", 2),
        ("Ph.D. Physics", 3),
        ("Doctorate in Physics", 3),
    ],
)
def test_higher_degrees_are_recognised(degree, level):
    assert get_degree_level(degree) == level


@pytest.mark.parametrize("line", ["MS Office", "MS Project", "MS SQL Server", "Diploma in Design"])
def test_software_and_diplomas_are_not_degrees(line):
    assert get_degree_level(line) == 0


def test_b_sc_gets_the_same_degree_credit_as_the_written_out_name():
    dotted = evaluate_education_match([{"degree": "B.Sc. in Computer Science"}], [BACHELOR])
    written = evaluate_education_match([{"degree": "Bachelor of Computer Science"}], [BACHELOR])
    # No dates on either line, so the status is unknown: the degree is named but
    # not confirmed, and it earns half of a finished degree (100) over no degree (75).
    assert dotted["detected_candidate_degree_level"] == 0
    assert dotted["named_degree_level"] == 1
    assert dotted["degree_level_match_score"] == 87.5
    # Degree credit is what this test is about. The field-similarity part depends
    # on the embedding model (or the offline fallback), so it is not compared.
    assert dotted["degree_level_match_score"] == written["degree_level_match_score"]


def test_unknown_degree_is_still_one_level_below_a_bachelor():
    result = evaluate_education_match([{"degree": "Diploma in Design"}], [BACHELOR])
    assert result["detected_candidate_degree_level"] == 0
    assert result["degree_level_match_score"] == 75.0


@pytest.mark.parametrize(
    "degree, level",
    [
        ("بكالوريوس هندسة الحاسبات", 1),
        ("ليسانس الآداب", 1),
        ("ماجستير إدارة الأعمال", 2),
        ("دكتوراه في الفيزياء", 3),
    ],
)
def test_degrees_written_in_arabic_are_recognised(degree, level):
    assert get_degree_level(degree) == level
