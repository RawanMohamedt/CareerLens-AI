"""How much do results move when the same CV and job are run again?

Takes several runs of one case and measures the differences that matter:
extracted skills, the matching score, the missing skills, the job title and the
provider that answered. Providers do not promise identical output, so the
report names what moved and by how much instead of expecting zero change.
"""
from __future__ import annotations

import statistics


def _norm(text) -> str:
    return " ".join(str(text or "").lower().split())


def _jaccard(a, b) -> float:
    a, b = {_norm(x) for x in a}, {_norm(x) for x in b}
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


def mean_pairwise_jaccard(sets: list[list[str]]) -> float:
    if len(sets) < 2:
        return 1.0
    values = [_jaccard(sets[i], sets[j]) for i in range(len(sets)) for j in range(i + 1, len(sets))]
    return round(sum(values) / len(values), 3)


def case_stability(runs: list[dict]) -> dict:
    """runs: results of one case, each with score, status, cv_skills, missing_required, job_title_read, job_provider."""
    ok = [r for r in runs if r.get("score") is not None]
    scores = [r["score"] for r in ok]
    return {
        "runs": len(runs),
        "failed_runs": len(runs) - len(ok),
        "score_min": min(scores) if scores else None,
        "score_max": max(scores) if scores else None,
        "score_range": round(max(scores) - min(scores), 2) if scores else None,
        "score_stdev": round(statistics.pstdev(scores), 2) if len(scores) > 1 else 0.0,
        "status_values": sorted({r.get("status") for r in ok if r.get("status")}),
        "status_changed": len({r.get("status") for r in ok}) > 1,
        "cv_skills_similarity": mean_pairwise_jaccard([r.get("cv_skills") or [] for r in ok]),
        "missing_skills_similarity": mean_pairwise_jaccard([r.get("missing_required") or [] for r in ok]),
        "job_titles": sorted({_norm(r.get("job_title_read")) for r in ok if r.get("job_title_read")}),
        "providers": sorted({str(r.get("job_provider")) for r in ok if r.get("job_provider")}),
    }


def summarize(per_case: dict[str, dict], max_score_range: float = 5.0) -> dict:
    """Roll the per-case numbers up and say which differences are acceptable.

    Acceptable here means: the score moved by at most `max_score_range` points
    and the verdict did not change. Anything else is listed as unstable.
    """
    cases = {k: v for k, v in per_case.items() if v["score_range"] is not None}
    unstable = sorted(
        k for k, v in cases.items() if v["status_changed"] or v["score_range"] > max_score_range
    )
    ranges = [v["score_range"] for v in cases.values()]
    return {
        "cases": len(cases),
        "mean_score_range": round(sum(ranges) / len(ranges), 2) if ranges else None,
        "max_score_range": max(ranges) if ranges else None,
        "verdict_changes": sorted(k for k, v in cases.items() if v["status_changed"]),
        "mean_cv_skills_similarity": round(sum(v["cv_skills_similarity"] for v in cases.values()) / len(cases), 3) if cases else None,
        "mean_missing_skills_similarity": round(sum(v["missing_skills_similarity"] for v in cases.values()) / len(cases), 3) if cases else None,
        "job_title_changes": sorted(k for k, v in cases.items() if len(v["job_titles"]) > 1),
        "provider_mix": sorted({p for v in cases.values() for p in v["providers"]}),
        "acceptable_rule": f"score range <= {max_score_range} points and no verdict change",
        "unstable": unstable,
    }
