"""Before and after reports.

A run file holds what was measured (see run_evaluation.py). `compare` lines two
run files up and lists improvements and regressions, so a change to a prompt, a
model or a threshold is judged on the same dataset instead of on a feeling.
"""
from __future__ import annotations

HEADLINE = [
    ("verdict.accuracy", "Verdict accuracy", True),
    ("verdict.macro_f1", "Macro F1", True),
    ("verdict.within_one_step", "Within one step (count)", True),
    ("separation.auc_suitable_vs_rest", "AUC suitable vs rest", True),
    ("ranking.pairwise_agreement", "Ranking agreement", True),
]


def _get(data: dict, path: str):
    cur = data
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def compare(before: dict, after: dict, tolerance: float = 0.0) -> dict:
    """Metric by metric difference plus the cases whose verdict changed."""
    rows, improvements, regressions = [], [], []
    for path, label, higher_is_better in HEADLINE:
        b, a = _get(before.get("metrics", {}), path), _get(after.get("metrics", {}), path)
        if not isinstance(b, (int, float)) or not isinstance(a, (int, float)):
            continue
        delta = round(a - b, 3)
        rows.append({"metric": label, "before": b, "after": a, "delta": delta})
        better = delta > tolerance if higher_is_better else delta < -tolerance
        worse = delta < -tolerance if higher_is_better else delta > tolerance
        (improvements if better else regressions if worse else []).append(f"{label}: {b} -> {a}")

    fixed, broken = [], []
    b_cases, a_cases = before.get("cases", {}), after.get("cases", {})
    for key in sorted(set(b_cases) & set(a_cases)):
        expected = a_cases[key].get("expected")
        b_ok = b_cases[key].get("predicted") == expected
        a_ok = a_cases[key].get("predicted") == expected
        if a_ok and not b_ok:
            fixed.append(key)
        if b_ok and not a_ok:
            broken.append(key)
    for key in broken:
        regressions.append(f"{key}: was right, now {a_cases[key].get('predicted')}")
    for key in fixed:
        improvements.append(f"{key}: was wrong, now right")
    return {"rows": rows, "improvements": improvements, "regressions": regressions, "fixed": fixed, "broken": broken}


def _meta_lines(run: dict) -> list[str]:
    m = run.get("meta", {})
    return [
        f"- Label: {m.get('label')}",
        f"- Date: {m.get('date')}",
        f"- Code version (git): {m.get('git_commit')}",
        f"- Evaluation dataset: {m.get('dataset')} ({m.get('cases_total')} cases, {m.get('cases_scored')} scored)",
        f"- LLM: {m.get('llm_models')}",
        f"- Prompt versions: {m.get('prompt_versions')}",
        f"- Embedding model: {m.get('embedding_model')}",
        f"- Weights: {m.get('weights')}; thresholds: {m.get('thresholds')}",
        f"- Execution time: {m.get('total_seconds')} s total, {m.get('mean_case_seconds')} s per case",
        f"- Errors: {len(m.get('errors', []))}" + (f" ({'; '.join(m['errors'][:5])})" if m.get("errors") else ""),
    ]


def to_markdown(run: dict, before: dict | None = None, note: str = "") -> str:
    """A readable report for one run, with a before/after section when `before` is given."""
    metrics = run.get("metrics", {})
    verdict = metrics.get("verdict", {})
    lines = ["# CareerLens evaluation report", "", *_meta_lines(run), ""]
    if note:
        lines += [note, ""]
    lines += [
        "## Matching",
        "",
        f"- Accuracy: {verdict.get('correct')}/{verdict.get('scored')} = {round(100 * verdict.get('accuracy', 0))}%",
        f"- Macro F1: {verdict.get('macro_f1')}",
        f"- Within one step: {verdict.get('within_one_step')}/{verdict.get('scored')}",
        f"- False accepts (a non-fit called suitable): {len(verdict.get('false_accepts', []))}",
        f"- False rejects (a fit called not suitable): {len(verdict.get('false_rejects', []))}",
        f"- AUC suitable vs rest: {metrics.get('separation', {}).get('auc_suitable_vs_rest')}",
        f"- Ranking agreement: {metrics.get('ranking', {}).get('pairwise_agreement')}",
        "",
        "Confusion table (rows expected, columns predicted)",
        "",
        "| expected | suitable | partial | not_suitable |",
        "|---|---|---|---|",
    ]
    for e, row in verdict.get("confusion", {}).items():
        lines.append(f"| {e} | {row['suitable']} | {row['partial']} | {row['not_suitable']} |")
    lines += ["", "Per class", "", "| class | precision | recall | F1 | support |", "|---|---|---|---|---|"]
    for c, s in verdict.get("per_class", {}).items():
        lines.append(f"| {c} | {s['precision']} | {s['recall']} | {s['f1']} | {s['support']} |")
    if verdict.get("wrong"):
        lines += ["", "Wrong cases: " + ", ".join(verdict["wrong"])]
    ext = metrics.get("extraction")
    if ext:
        lines += ["", "## Extraction (English CVs and jobs, micro-averaged)", "", "| field | precision | recall | F1 | gold items |", "|---|---|---|---|---|"]
        for scope in ("cv", "job"):
            for field, s in ext.get(scope, {}).items():
                lines.append(f"| {scope}.{field} | {s['precision']} | {s['recall']} | {s['f1']} | {s['gold']} |")
    stab = metrics.get("stability")
    if stab:
        lines += [
            "", "## Stability", "",
            f"- Cases repeated: {stab['cases']}; mean score range {stab['mean_score_range']}, max {stab['max_score_range']}",
            f"- Verdict changes between runs: {len(stab['verdict_changes'])} {stab['verdict_changes']}",
            f"- Extracted skills similarity between runs: {stab['mean_cv_skills_similarity']}",
            f"- Missing skills similarity between runs: {stab['mean_missing_skills_similarity']}",
            f"- Job title changes: {stab['job_title_changes']}; providers seen: {stab['provider_mix']}",
            f"- Acceptable means: {stab['acceptable_rule']}. Unstable cases: {stab['unstable']}",
        ]
    if before is not None:
        diff = compare(before, run)
        lines += ["", f"## Before and after (before: {before.get('meta', {}).get('label')})", "", "| metric | before | after | change |", "|---|---|---|---|"]
        for r in diff["rows"]:
            lines.append(f"| {r['metric']} | {r['before']} | {r['after']} | {r['delta']:+} |")
        lines += ["", "Improvements:"] + [f"- {x}" for x in diff["improvements"]] if diff["improvements"] else ["", "Improvements: none"]
        lines += ["", "Regressions:"] + [f"- {x}" for x in diff["regressions"]] if diff["regressions"] else ["", "Regressions: none"]
    lines += ["", "## Honest notes", "", "- The expected verdicts were fixed before the run (not by independent reviewers) and the scoring was never tuned to them.",
              "- The data is fictional. A small set (a few dozen pairs) shows direction, not a precise accuracy.",
              "- Model providers do not promise identical output between runs."]
    return "\n".join(lines) + "\n"
