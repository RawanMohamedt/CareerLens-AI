"""Compare embedding models on the same labeled pairs.

The current model is all-MiniLM-L6-v2. A different model replaces it only if it
is clearly better on this same dataset (see datasets/v1/skill_pairs.csv and
responsibility_pairs.csv, labels fixed in advance). The report shows precision,
recall and F1 at the app's own threshold, the best F1 any threshold could give,
AUC (how well the similarity orders the pairs), time and model size.

    python evaluation/embedding_comparison.py                     # default list
    python evaluation/embedding_comparison.py sentence-transformers/all-MiniLM-L12-v2

Models are downloaded once from Hugging Face and run on the local CPU. No paid
service and no API key.
"""
from __future__ import annotations

import csv
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

DATA = HERE / "datasets" / "v1"
DEFAULT_MODELS = [
    "sentence-transformers/all-MiniLM-L6-v2",   # current
    "sentence-transformers/all-MiniLM-L12-v2",
    "sentence-transformers/paraphrase-MiniLM-L6-v2",
    "BAAI/bge-small-en-v1.5",
    "intfloat/e5-small-v2",
    "sentence-transformers/all-mpnet-base-v2",
]
# Models that need a prefix on every text.
PREFIX = {"intfloat/e5-small-v2": "query: "}


def _pairs(name: str, a: str, b: str, positive: set[str]):
    with open(DATA / name, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return [r[a] for r in rows], [r[b] for r in rows], [1 if r["label"] in positive else 0 for r in rows]


def prf_at(sims, labels, threshold):
    pred = [s >= threshold for s in sims]
    tp = sum(1 for p, y in zip(pred, labels) if p and y)
    fp = sum(1 for p, y in zip(pred, labels) if p and not y)
    fn = sum(1 for p, y in zip(pred, labels) if not p and y)
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return {"precision": round(p, 3), "recall": round(r, 3), "f1": round(2 * p * r / (p + r), 3) if p + r else 0.0}


def auc(sims, labels):
    pos = [s for s, y in zip(sims, labels) if y]
    neg = [s for s, y in zip(sims, labels) if not y]
    wins = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return round(wins / (len(pos) * len(neg)), 3)


def best_threshold(sims, labels):
    best = (0.0, 0.0)
    for t in np.arange(0.2, 0.95, 0.01):
        f = prf_at(sims, labels, t)["f1"]
        if f > best[0]:
            best = (f, round(float(t), 2))
    return {"f1": best[0], "threshold": best[1]}


def evaluate(model_name: str) -> dict:
    from sentence_transformers import SentenceTransformer

    started = time.monotonic()
    model = SentenceTransformer(model_name)
    load_seconds = time.monotonic() - started
    prefix = PREFIX.get(model_name, "")

    def sims(left, right):
        t0 = time.monotonic()
        a = model.encode([prefix + x for x in left], normalize_embeddings=True, convert_to_numpy=True)
        b = model.encode([prefix + x for x in right], normalize_embeddings=True, convert_to_numpy=True)
        return [float(x) for x in np.sum(a * b, axis=1)], time.monotonic() - t0

    from matching_engine import RESPONSIBILITY_THRESHOLD, SKILL_MATCH_THRESHOLD

    sl, sr, sy = _pairs("skill_pairs.csv", "cv_skill", "requirement", {"same"})
    s_sims, s_time = sims(sl, sr)
    rl, rr, ry = _pairs("responsibility_pairs.csv", "cv_line", "job_responsibility", {"match"})
    r_sims, r_time = sims(rl, rr)
    params = sum(p.numel() for p in model.parameters())
    return {
        "model": model_name,
        "skills": {"at_app_threshold": {"threshold": SKILL_MATCH_THRESHOLD, **prf_at(s_sims, sy, SKILL_MATCH_THRESHOLD)},
                   "best": best_threshold(s_sims, sy), "auc": auc(s_sims, sy)},
        "responsibilities": {"at_app_threshold": {"threshold": RESPONSIBILITY_THRESHOLD, **prf_at(r_sims, ry, RESPONSIBILITY_THRESHOLD)},
                             "best": best_threshold(r_sims, ry), "auc": auc(r_sims, ry)},
        "seconds_per_100_pairs": round((s_time + r_time) / (len(sy) + len(ry)) * 100, 2),
        "load_seconds": round(load_seconds, 1),
        "parameters_millions": round(params / 1e6, 1),
        "size_mb_fp32": round(params * 4 / 1e6),
    }


def to_markdown(results: list[dict]) -> str:
    lines = [
        "# Embedding model comparison", "",
        f"Dataset: datasets/v1 ({len(_pairs('skill_pairs.csv', 'cv_skill', 'requirement', {'same'})[2])} skill pairs, "
        f"{len(_pairs('responsibility_pairs.csv', 'cv_line', 'job_responsibility', {'match'})[2])} responsibility pairs, labels fixed in advance).",
        "Positive = the CV text really covers the job text. The app uses 0.72 for skills and 0.48 for responsibilities.", "",
        "| model | skills F1 at 0.72 (P/R) | skills best F1 (thr) | skills AUC | resp. F1 at 0.48 (P/R) | resp. best F1 (thr) | resp. AUC | s per 100 pairs | size MB |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        s, p = r["skills"], r["responsibilities"]
        sa, pa = s["at_app_threshold"], p["at_app_threshold"]
        lines.append(
            f"| {r['model']} | {sa['f1']} ({sa['precision']}/{sa['recall']}) | {s['best']['f1']} ({s['best']['threshold']}) | {s['auc']} "
            f"| {pa['f1']} ({pa['precision']}/{pa['recall']}) | {p['best']['f1']} ({p['best']['threshold']}) | {p['auc']} "
            f"| {r['seconds_per_100_pairs']} | {r['size_mb_fp32']} |"
        )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    models = sys.argv[1:] or DEFAULT_MODELS
    out = []
    for name in models:
        try:
            out.append(evaluate(name))
            print("done", name, flush=True)
        except Exception as error:  # a model that cannot load is reported, not hidden
            print("FAILED", name, str(error)[:150], flush=True)
    (HERE / "reports").mkdir(exist_ok=True)
    (HERE / "reports" / "embedding_comparison.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    (HERE / "reports" / "embedding_comparison.md").write_text(to_markdown(out), encoding="utf-8")
    print(to_markdown(out))
