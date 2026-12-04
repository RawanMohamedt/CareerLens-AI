"""Metrics for the matching result: verdict, ranking and score meaning.

A score between 0 and 100 is not correct just because it is a number. These
checks compare it with verdicts decided by a person before the run:

- verdict accuracy, per-class precision/recall/F1, macro F1 and the confusion table
- false accepts (a clear non-fit called suitable) and false rejects
- how far off the wrong verdicts are (never more than one step off?)
- ranking: for the same job, do better-fitting CVs get higher scores?
- score separation: do scores of suitable pairs sit above the others (AUC)?
"""
from __future__ import annotations

import itertools

CLASSES = ["suitable", "partial", "not_suitable"]

# How the app's five statuses map to the three expected verdicts. Fixed in advance.
STATUS_TO_CLASS = {
    "Accepted for Interview": "suitable",
    "Potentially Suitable": "suitable",
    "Needs Review": "partial",
    "Rejected": "not_suitable",
    "Not Accepted (Seniority / Skill Gap)": "not_suitable",
}
_RANK = {"suitable": 2, "partial": 1, "not_suitable": 0}


def verdict_metrics(rows: list[dict]) -> dict:
    """rows: [{"key", "expected", "predicted", "score"}]. Rows without a prediction are counted as failed."""
    scored = [r for r in rows if r.get("predicted") in CLASSES]
    failed = [r["key"] for r in rows if r.get("predicted") not in CLASSES]
    n = len(scored)
    confusion = {e: {p: 0 for p in CLASSES} for e in CLASSES}
    for r in scored:
        confusion[r["expected"]][r["predicted"]] += 1
    right = sum(confusion[c][c] for c in CLASSES)

    per_class = {}
    for c in CLASSES:
        tp = confusion[c][c]
        predicted = sum(confusion[e][c] for e in CLASSES)
        expected = sum(confusion[c].values())
        p = tp / predicted if predicted else 0.0
        rc = tp / expected if expected else 0.0
        per_class[c] = {
            "precision": round(p, 3), "recall": round(rc, 3),
            "f1": round(2 * p * rc / (p + rc), 3) if p + rc else 0.0, "support": expected,
        }
    present = [c for c in CLASSES if per_class[c]["support"]]
    macro_f1 = sum(per_class[c]["f1"] for c in present) / len(present) if present else 0.0

    false_accepts = [r["key"] for r in scored if r["predicted"] == "suitable" and r["expected"] == "not_suitable"]
    false_rejects = [r["key"] for r in scored if r["predicted"] == "not_suitable" and r["expected"] == "suitable"]
    one_step = sum(1 for r in scored if abs(_RANK[r["predicted"]] - _RANK[r["expected"]]) <= 1)
    return {
        "cases": len(rows), "scored": n, "failed": failed,
        "accuracy": round(right / n, 3) if n else 0.0,
        "correct": right,
        "macro_f1": round(macro_f1, 3),
        "within_one_step": one_step,
        "per_class": per_class,
        "confusion": confusion,
        "false_accepts": false_accepts,
        "false_rejects": false_rejects,
        "wrong": [r["key"] for r in scored if r["predicted"] != r["expected"]],
    }


def _auc(positive: list[float], negative: list[float]) -> float:
    if not positive or not negative:
        return float("nan")
    wins = sum((p > n) + 0.5 * (p == n) for p in positive for n in negative)
    return wins / (len(positive) * len(negative))


def score_separation(rows: list[dict]) -> dict:
    """Do scores order the verdicts? AUC 1.0 = perfect, 0.5 = no better than chance."""
    scored = [r for r in rows if isinstance(r.get("score"), (int, float)) and r.get("expected") in CLASSES]
    by = {c: [r["score"] for r in scored if r["expected"] == c] for c in CLASSES}
    means = {c: round(sum(v) / len(v), 2) for c, v in by.items() if v}
    return {
        "mean_score": means,
        "auc_suitable_vs_rest": round(_auc(by["suitable"], by["partial"] + by["not_suitable"]), 3),
        "auc_suitable_vs_partial": round(_auc(by["suitable"], by["partial"]), 3),
        "auc_partial_vs_not_suitable": round(_auc(by["partial"], by["not_suitable"]), 3),
    }


def ranking_agreement(rows: list[dict]) -> dict:
    """For each job, the share of CV pairs with different expected verdicts that the scores order correctly."""
    jobs: dict[str, list[dict]] = {}
    for r in rows:
        if isinstance(r.get("score"), (int, float)) and r.get("expected") in CLASSES:
            jobs.setdefault(r["job_id"], []).append(r)
    agree = total = 0
    per_job = {}
    for job, items in sorted(jobs.items()):
        a = t = 0
        for x, y in itertools.combinations(items, 2):
            if _RANK[x["expected"]] == _RANK[y["expected"]]:
                continue
            hi, lo = (x, y) if _RANK[x["expected"]] > _RANK[y["expected"]] else (y, x)
            t += 1
            a += (hi["score"] > lo["score"]) + 0.5 * (hi["score"] == lo["score"])
        if t:
            per_job[job] = round(a / t, 3)
        agree, total = agree + a, total + t
    return {"pairwise_agreement": round(agree / total, 3) if total else float("nan"), "pairs": total, "per_job": per_job}


def all_matching_metrics(rows: list[dict]) -> dict:
    return {
        "verdict": verdict_metrics(rows),
        "separation": score_separation(rows),
        "ranking": ranking_agreement(rows),
    }
