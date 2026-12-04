"""Regression tests: a broad CV skill must not satisfy a more specific requirement.

Semantic similarity is mocked in every test here, so the results are deterministic
and do not depend on the embedding model being installed or reachable.
"""

import numpy as np
import pytest

import matching_engine as engine


def _fake_matrix(sim):
    """Stand-in for compute_similarity_matrix: every CV/requirement pair gets `sim`."""

    def fake(candidate_items, target_items):
        c_valid = [engine.clean_text(c) for c in candidate_items]
        t_valid = [engine.clean_text(t) for t in target_items]
        return np.full((len(c_valid), len(t_valid)), float(sim)), c_valid, t_valid

    return fake


@pytest.fixture
def mocked_similarity(monkeypatch):
    """Turn off the real model and expose a switch for the similarity value."""
    monkeypatch.setattr(engine, "load_model", lambda: None)

    def apply(sim):
        monkeypatch.setattr(engine, "compute_similarity_matrix", _fake_matrix(sim))

    return apply


SIMILARITIES = [0.99, 0.9, 0.8, 0.72, 0.6]


def _match(cv_skills, required, mocked_similarity, sim):
    mocked_similarity(sim)
    return engine.evaluate_skills_match(cv_skills, required)


# 1. "SQL Server Administration" required, CV has only "SQL": never a match.
@pytest.mark.parametrize("sim", SIMILARITIES)
def test_sql_does_not_match_sql_server_administration(sim, mocked_similarity):
    res = _match(["SQL"], ["SQL Server Administration"], mocked_similarity, sim)
    assert res["matched_required_skills"] == []
    assert res["skill_explanations"][0]["status"] in {"missing", "review"}
    assert res["score"] < 100.0


# 2. "SQL" required, CV has "PostgreSQL": still a match (a specific tool covers the general skill).
def test_postgresql_matches_sql(mocked_similarity):
    res = _match(["PostgreSQL"], ["SQL"], mocked_similarity, 0.1)
    assert res["matched_required_skills"] == ["SQL"]
    assert res["skill_explanations"][0]["method"] == "implied"


# 3. Exact skill still matches exactly.
def test_python_matches_python(mocked_similarity):
    res = _match(["Python"], ["Python"], mocked_similarity, 0.1)
    assert res["matched_required_skills"] == ["Python"]
    assert res["skill_explanations"][0]["method"] == "exact"


# 4. Normalisation still handles the ".js" form in both directions.
@pytest.mark.parametrize("cv,req", [(["React"], "React.js"), (["React.js"], "React")])
def test_react_and_react_js_match(cv, req, mocked_similarity):
    res = _match(cv, [req], mocked_similarity, 0.1)
    assert res["matched_required_skills"] == [req]


# 5. "PostgreSQL" required, CV has only "SQL": never a match.
@pytest.mark.parametrize("sim", SIMILARITIES)
def test_sql_does_not_match_postgresql(sim, mocked_similarity):
    res = _match(["SQL"], ["PostgreSQL"], mocked_similarity, sim)
    assert res["matched_required_skills"] == []
    assert res["skill_explanations"][0]["status"] in {"missing", "review"}


# 5b. The same rule holds when the requirement carries extra words.
@pytest.mark.parametrize("sim", SIMILARITIES)
def test_sql_does_not_match_postgresql_administration(sim, mocked_similarity):
    res = _match(["SQL"], ["PostgreSQL Administration"], mocked_similarity, sim)
    assert res["matched_required_skills"] == []
    assert res["skill_explanations"][0]["status"] in {"missing", "review"}


# 6. "FastAPI OR Django" with Django on the CV: one alternative is enough.
def test_alternative_requirement_still_matches(mocked_similarity):
    res = _match(["Django"], ["FastAPI OR Django"], mocked_similarity, 0.1)
    assert res["matched_required_skills"] == ["FastAPI OR Django"]
    assert res["skill_explanations"][0]["method"] == "alternative"


# 7. Compound requirements (head skill + qualifiers) keep working.
def test_compound_requirement_still_matches(mocked_similarity):
    mocked_similarity(0.1)
    cv = ["Figma", "Auto Layout", "Components", "Variants"]
    res = engine.evaluate_skills_match(cv, ["Figma (auto layout, components, variants)"])
    assert res["matched_required_skills"] == ["Figma (auto layout, components, variants)"]


def test_compound_requirement_head_only_is_a_review(mocked_similarity):
    mocked_similarity(0.1)
    res = engine.evaluate_skills_match(["Figma"], ["Figma (auto layout, components, variants)"])
    assert res["matched_required_skills"] == []
    assert res["review_required_skills"] == ["Figma (auto layout, components, variants)"]


# Semantic matching itself is not disabled: it still raises related skills to review.
def test_semantic_fallback_keeps_related_skill_as_review(mocked_similarity):
    res = _match(["Kubernetes"], ["Container Orchestration"], mocked_similarity, 0.85)
    assert res["matched_required_skills"] == []
    assert res["review_required_skills"] == ["Container Orchestration"]
    assert res["skill_explanations"][0]["method"] == "semantic"


# A legitimate semantic match, where the names themselves back the score, is kept.
def test_legitimate_semantic_match_is_preserved(mocked_similarity):
    res = _match(["Data Analysis"], ["Data Analytics"], mocked_similarity, 0.85)
    assert res["matched_required_skills"] == ["Data Analytics"]
    assert res["skill_explanations"][0]["method"] == "semantic"


# A general skill against a specialised requirement: similarity alone is not a match.
@pytest.mark.parametrize("sim", SIMILARITIES)
def test_sql_does_not_match_data_warehousing(sim, mocked_similarity):
    res = _match(["SQL"], ["Data Warehousing"], mocked_similarity, sim)
    assert res["matched_required_skills"] == []
    assert res["skill_explanations"][0]["status"] in {"missing", "review"}


GENERAL_TO_SPECIALISED = [
    ("SQL", "Data Warehousing"),
    ("SQL", "ETL Pipelines"),
    ("SQL", "Data Modeling"),
    ("SQL", "Business Intelligence"),
    ("SQL", "Query Optimization"),
    ("SQL", "Data Architecture"),
    ("Python", "Machine Learning"),
    ("Python", "Data Science"),
    ("Python", "Backend Development"),
    ("Python", "Data Pipelines"),
    ("Excel", "Financial Modeling"),
    ("Excel", "Pivot Tables"),
    ("Git", "CI/CD Pipelines"),
    ("Git", "Release Management"),
    ("AWS", "Cloud Architecture"),
    ("AWS", "Infrastructure as Code"),
    ("JavaScript", "Frontend Architecture"),
    ("HTML", "Responsive Design"),
    ("Communication", "Stakeholder Management"),
    ("Machine Learning", "Deep Learning"),
    ("Docker", "Kubernetes Orchestration"),
    ("Docker", "Microservices Architecture"),
]


@pytest.mark.parametrize("cv,req", GENERAL_TO_SPECIALISED)
@pytest.mark.parametrize("sim", [0.99, 0.8, 0.6])
def test_general_skill_does_not_satisfy_specialised_requirement(cv, req, sim, mocked_similarity):
    res = _match([cv], [req], mocked_similarity, sim)
    assert res["matched_required_skills"] == []
    assert res["skill_explanations"][0]["status"] in {"missing", "review"}


def test_semantic_confirmation_helpers():
    assert engine._word_related("analysis", "analytics")
    assert engine._word_related("test", "testing")
    assert not engine._word_related("sql", "warehousing")
    assert engine._can_confirm_match("data analysis", "data analytics")
    assert not engine._can_confirm_match("sql", "data warehousing")
    assert not engine._can_confirm_match("machine learning", "deep learning")
    assert engine._can_confirm_match("sql", "postgresql")


# A broader skill that is only name-level missing can still be pulled up to review,
# but never to a match, by similarity.
def test_broader_skill_can_only_reach_review_by_similarity(mocked_similarity):
    res = _match(["SQL"], ["Microsoft SQL Server Administration"], mocked_similarity, 0.95)
    assert res["matched_required_skills"] == []
    assert res["skill_explanations"][0]["status"] in {"missing", "review"}


def test_more_general_helper():
    assert engine._is_more_general("sql", "sql server administration")
    assert engine._is_more_general("sql", "postgresql")
    assert engine._is_more_general("sql", "postgresql administration")
    assert not engine._is_more_general("postgresql", "sql")
    assert not engine._is_more_general("python", "python development")
