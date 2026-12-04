"""Tests for the evaluation tools. No network, no LLM, no embedding model needed."""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from evaluation import extraction_metrics as xm  # noqa: E402
from evaluation import gold, matching_metrics as mm, report, stability  # noqa: E402

DATA = ROOT / "evaluation" / "datasets" / "v1"


def test_prf_perfect_and_partial():
    assert xm.prf(["Python", "SQL"], ["python", "sql"])["f1"] == 1.0
    r = xm.prf(["Python", "Java"], ["Python", "SQL"])
    assert r["precision"] == 0.5 and r["recall"] == 0.5


def test_prf_empty_both_is_perfect():
    assert xm.prf([], [])["f1"] == 1.0


def test_verdict_metrics_counts_and_failures():
    rows = [
        {"key": "a", "expected": "suitable", "predicted": "suitable", "score": 90},
        {"key": "b", "expected": "partial", "predicted": "not_suitable", "score": 40},
        {"key": "c", "expected": "not_suitable", "predicted": None, "score": None},
    ]
    m = mm.verdict_metrics(rows)
    assert m["accuracy"] == 0.5
    assert "c" in m["failed"]


def test_auc_orders_scores():
    assert mm._auc([90, 80], [10, 20]) == 1.0
    assert mm._auc([10], [90]) == 0.0


def test_stability_detects_variation():
    runs = [
        {"score": 70, "status": "partial", "cv_skills": ["a", "b"]},
        {"score": 78, "status": "suitable", "cv_skills": ["a"]},
        {"score": None},
    ]
    s = stability.case_stability(runs)
    assert s["failed_runs"] == 1 and s["score_range"] == 8 and s["status_changed"]
    assert stability.mean_pairwise_jaccard([["a"], ["a"]]) == 1.0


def _run(pred_by_case, accuracy):
    return {
        "metrics": {"verdicts": {"accuracy": accuracy}},
        "cases": {k: {"expected": "suitable", "predicted": p} for k, p in pred_by_case.items()},
    }


def test_report_compare_finds_fixed_and_broken():
    before = _run({"x": "partial", "y": "suitable"}, 0.5)
    after = _run({"x": "suitable", "y": "partial"}, 0.5)
    result = report.compare(before, after)
    assert result["fixed"] == ["x"] and result["broken"] == ["y"]
    assert any("y" in line for line in result["regressions"])


def test_gold_parses_fictional_cv():
    cv_files = sorted((DATA / "cvs").glob("*en*.txt")) or sorted((DATA / "cvs").glob("*.txt"))
    assert cv_files, "fixtures missing"
    parsed = gold.cv_gold(cv_files[0].read_text(encoding="utf-8"))
    assert parsed["skills"], "gold skills should not be empty"


def test_fixtures_are_labeled():
    with open(DATA / "cases.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert {r["expected"] for r in rows} <= {"suitable", "partial", "not_suitable"}
    for name, labels in (("skill_pairs.csv", {"same", "related", "different"}), ("responsibility_pairs.csv", {"match", "no"})):
        with open(DATA / name, encoding="utf-8") as f:
            assert {r["label"] for r in csv.DictReader(f)} <= labels


def test_no_real_looking_personal_data_in_fixtures():
    import re

    for p in DATA.rglob("*.txt"):
        text = p.read_text(encoding="utf-8")
        for email in re.findall(r"[\w.+-]+@[\w-]+\.[\w.]+", text):
            assert email.endswith(("example.com", "example.org", "example.test")), (p.name, email)


def test_mlflow_flatten_and_split():
    from evaluation import mlflow_tracking as mt

    run = {"meta": {"label": "x", "weights": {"skills": 45}, "cases_total": 2},
           "metrics": {"verdict": {"accuracy": 0.5, "ok": True, "name": "a"}}}
    params, metrics = mt.split_run(run)
    assert params["weights.skills"] == "45" and params["label"] == "x"
    assert metrics["verdict.accuracy"] == 0.5 and "verdict.ok" not in metrics
    assert metrics["run.cases_total"] == 2.0


def test_mlflow_missing_is_not_an_error(monkeypatch):
    import builtins
    from evaluation import mlflow_tracking as mt

    real = builtins.__import__

    def fake(name, *a, **k):
        if name == "mlflow":
            raise ImportError
        return real(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", fake)
    assert mt.log_run({"meta": {}, "metrics": {}}) is None
