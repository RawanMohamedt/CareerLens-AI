"""Precision, recall and F1 for what the app extracts from a CV or a job text.

Every field is scored on its own. Comparison is by normalized text, so "Node.js"
and "nodejs", or "B.Sc. in Computer Science" and "b sc computer science", match.
No model is called here. The gold answers come from evaluation/gold.py.
"""
from __future__ import annotations

import re
from typing import Iterable

_FICTIONAL = re.compile(r"\(fictional\)", re.I)


def _norm(text) -> str:
    text = _FICTIONAL.sub(" ", str(text or "").lower())
    text = text.replace("&", " and ")
    text = re.sub(r"[^a-z0-9+#]+", " ", text)
    return " ".join(text.split())


def _skill_key(text) -> str:
    from matching_engine import canonical_skill

    return canonical_skill(text) or _norm(text)


def prf(predicted: Iterable[str], gold: Iterable[str], key=_norm) -> dict:
    """Precision, recall and F1 of two lists compared as sets of normalized keys."""
    pred = {key(x) for x in predicted if key(x)}
    ref = {key(x) for x in gold if key(x)}
    hit = pred & ref
    precision = len(hit) / len(pred) if pred else (1.0 if not ref else 0.0)
    recall = len(hit) / len(ref) if ref else (1.0 if not pred else 0.0)
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "f1": round(f1, 3),
        "predicted": len(pred),
        "gold": len(ref),
        "correct": len(hit),
        "missed": sorted(ref - pred),
        "extra": sorted(pred - ref),
    }


def prf_contains(predicted: Iterable[str], gold: Iterable[str]) -> dict:
    """Like prf, but two texts match when one contains the other.

    Used for education, where the app returns the degree ("B.Sc. in Computer
    Science") and the gold line also holds the university and the year.
    """
    pred = sorted({_norm(x) for x in predicted if _norm(x)})
    ref = sorted({_norm(x) for x in gold if _norm(x)})

    def same(a, b):
        return a in b or b in a

    correct_pred = [p for p in pred if any(same(p, g) for g in ref)]
    correct_gold = [g for g in ref if any(same(p, g) for p in pred)]
    precision = len(correct_pred) / len(pred) if pred else (1.0 if not ref else 0.0)
    recall = len(correct_gold) / len(ref) if ref else (1.0 if not pred else 0.0)
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "precision": round(precision, 3), "recall": round(recall, 3), "f1": round(f1, 3),
        "predicted": len(pred), "gold": len(ref), "correct": len(correct_gold),
        "missed": [g for g in ref if g not in correct_gold], "extra": [p for p in pred if p not in correct_pred],
    }


def _experience_keys(items) -> list[str]:
    keys = []
    for item in items or []:
        if isinstance(item, dict):
            title, company = _norm(item.get("title")), _norm(item.get("company"))
        else:
            title, company = _norm(item), ""
        if title or company:
            keys.append(f"{title} @ {company}")
    return keys


def _degree_keys(items) -> list[str]:
    keys = []
    for item in items or []:
        text = item.get("degree") if isinstance(item, dict) else item
        if _norm(text):
            keys.append(_norm(text))
    return keys


def _name_keys(items) -> list[str]:
    out = []
    for item in items or []:
        text = item.get("name") if isinstance(item, dict) else item
        if _norm(text):
            out.append(_norm(text))
    return out


def score_cv_extraction(extracted: dict, gold: dict) -> dict:
    """Score one CV. `extracted` is ai_extracted_info, `gold` comes from gold.cv_gold."""
    return {
        "skills": prf(extracted.get("skills") or [], gold.get("skills") or [], key=_skill_key),
        "experience": prf(_experience_keys(extracted.get("experience")), _experience_keys(gold.get("experience"))),
        "education": prf_contains(_degree_keys(extracted.get("education")), _degree_keys(gold.get("education"))),
        "projects": prf(_name_keys(extracted.get("projects")), _name_keys(gold.get("projects"))),
        "certifications": prf(_name_keys(extracted.get("certifications")), _name_keys(gold.get("certifications"))),
    }


def score_job_extraction(extracted: dict, gold: dict) -> dict:
    """Score one job text. `gold` comes from gold.job_gold."""
    return {
        "required_skills": prf(extracted.get("required_skills") or [], gold.get("required_skills") or [], key=_skill_key),
        "responsibilities": prf(extracted.get("responsibilities") or [], gold.get("responsibilities") or []),
    }


def aggregate(per_item: list[dict]) -> dict:
    """Micro-averaged scores per field over many items: counts are summed first."""
    fields: dict[str, dict] = {}
    for item in per_item:
        for field, s in item.items():
            acc = fields.setdefault(field, {"predicted": 0, "gold": 0, "correct": 0, "items": 0})
            acc["predicted"] += s["predicted"]
            acc["gold"] += s["gold"]
            acc["correct"] += s["correct"]
            acc["items"] += 1
    out = {}
    for field, acc in fields.items():
        p = acc["correct"] / acc["predicted"] if acc["predicted"] else 0.0
        r = acc["correct"] / acc["gold"] if acc["gold"] else 0.0
        f = 2 * p * r / (p + r) if p + r else 0.0
        out[field] = {"precision": round(p, 3), "recall": round(r, 3), "f1": round(f, 3), **acc}
    return out
