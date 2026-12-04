"""Run the CareerLens evaluation and write a report.

Modes
  live     runs the real pipeline (CV reading, job reading, matching). Calls the
           model providers, so GROQ_API_KEY and/or GEMINI_API_KEY must be set.
           Stops at the first rate-limit answer so it never pushes a shared key.
  replay   runs only the matching, from extractions saved by an earlier live run.
           No provider call, so it is free and repeatable. Use it to test a
           change to the matching code or its thresholds.
  metrics  recomputes the metrics from an existing run file.

Examples
  python evaluation/run_evaluation.py --mode live --language en --save-extractions evaluation/extractions/v1 --label baseline
  python evaluation/run_evaluation.py --mode live --language en --repeat 3 --label stability
  python evaluation/run_evaluation.py --mode replay --extractions evaluation/extractions/v1 --label after-change --before evaluation/reports/baseline.json
  python evaluation/run_evaluation.py --mode metrics --run evaluation/datasets/v1/baseline_results_v0.json

The expected verdicts are decided before the run. Never tune the scoring to them.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import extraction_metrics as xm  # noqa: E402
import gold  # noqa: E402
import matching_metrics as mm  # noqa: E402
import report  # noqa: E402
import stability  # noqa: E402

DATASET_NAME = "v1"
DATASET = HERE / "datasets" / DATASET_NAME
REPORTS = HERE / "reports"


class RateLimited(Exception):
    """A provider said the key is rate limited. The run stops instead of retrying."""


def _git_commit() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=HERE.parent, capture_output=True, text=True, timeout=10
        ).stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def load_cases(language: str = "", only: str = "") -> list[dict]:
    cases = []
    with open(DATASET / "cases.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            row["key"] = f"{row['cv_id']}-{row['job_id']}"
            cases.append(row)
    if language:
        cases = [c for c in cases if c["language"] == language]
    keys = {x for x in only.split(",") if x}
    return [c for c in cases if not keys or c["key"] in keys]


def find_cv(cv_id: str) -> Path:
    for ext in (".txt", ".pdf", ".docx"):
        p = DATASET / "cvs" / f"{cv_id}{ext}"
        if p.is_file():
            return p
    raise FileNotFoundError(cv_id)


# ---------------------------------------------------------------- one case

def summarize_match(match: dict, cv: dict, job: dict) -> dict:
    skills = (match.get("breakdown") or {}).get("skills") or {}
    ai = cv.get("ai_extracted_info") or {}
    return {
        "score": match.get("matching_score"),
        "status": match.get("status"),
        "predicted": mm.STATUS_TO_CLASS.get(match.get("status")),
        "seniority_warning": bool(match.get("seniority_warning")),
        "sub_scores": match.get("sub_scores"),
        "relevance": match.get("relevance"),
        "job_provider": job.get("provider"),
        "job_title_read": job.get("job_title"),
        "job_field_read": job.get("career_field"),
        "cv_skills": ai.get("skills") or [],
        "missing_required": skills.get("missing_required_skills") or [],
    }


def run_live_case(cv_path: Path, jd_text: str, save_dir: Path | None, cv_id: str, job_id: str) -> dict:
    from job_description_analyzer import analyze_job_description, jd_cache_clear
    from main import analyze_cv
    from matching_engine import match_cv_to_job

    started = time.monotonic()
    jd_cache_clear()  # a repeat must really call the model again
    cv = analyze_cv(cv_path)
    if not cv.get("ai_extracted_info"):
        err = str(cv.get("ai_extraction_error"))
        if "rate limited" in err.lower() or "429" in err:
            raise RateLimited(err[:200])
        raise RuntimeError("CV extraction failed: " + err[:200])
    job = analyze_job_description(jd_text)
    match = match_cv_to_job(cv, job)
    if save_dir:
        save_dir.mkdir(parents=True, exist_ok=True)
        (save_dir / f"cv_{cv_id}.json").write_text(json.dumps(cv, ensure_ascii=False, indent=1), encoding="utf-8")
        (save_dir / f"job_{job_id}.json").write_text(json.dumps(job, ensure_ascii=False, indent=1), encoding="utf-8")
    out = summarize_match(match, cv, job)
    out["seconds"] = round(time.monotonic() - started, 1)
    return out


def run_replay_case(extractions: Path, cv_id: str, job_id: str) -> dict:
    from matching_engine import match_cv_to_job

    started = time.monotonic()
    cv = json.loads((extractions / f"cv_{cv_id}.json").read_text(encoding="utf-8"))
    job = json.loads((extractions / f"job_{job_id}.json").read_text(encoding="utf-8"))
    out = summarize_match(match_cv_to_job(cv, job), cv, job)
    out["seconds"] = round(time.monotonic() - started, 2)
    return out


# ---------------------------------------------------------------- metrics

def extraction_scores(extractions: Path | None, cases: list[dict]) -> dict | None:
    """Precision, recall and F1 of CV and job extraction against the gold answers (English files only)."""
    if not extractions or not extractions.is_dir():
        return None
    cv_scores, job_scores, seen_cv, seen_job = [], [], set(), set()
    for c in cases:
        if c["language"] != "en":
            continue
        cv_file, job_file = extractions / f"cv_{c['cv_id']}.json", extractions / f"job_{c['job_id']}.json"
        if c["cv_id"] not in seen_cv and cv_file.is_file():
            seen_cv.add(c["cv_id"])
            cv = json.loads(cv_file.read_text(encoding="utf-8"))
            g = gold.cv_gold(find_cv(c["cv_id"]).read_text(encoding="utf-8"))
            cv_scores.append(xm.score_cv_extraction(cv.get("ai_extracted_info") or {}, g))
        if c["job_id"] not in seen_job and job_file.is_file():
            seen_job.add(c["job_id"])
            job = json.loads(job_file.read_text(encoding="utf-8"))
            g = gold.job_gold(gold.job_text(DATASET / "jobs" / f"{c['job_id']}.txt"))
            job_scores.append(xm.score_job_extraction(job, g))
    if not cv_scores and not job_scores:
        return None
    return {"cv": xm.aggregate(cv_scores), "job": xm.aggregate(job_scores), "cvs": len(cv_scores), "jobs": len(job_scores)}


def metric_rows(cases: list[dict], results: dict) -> list[dict]:
    rows = []
    for c in cases:
        r = results.get(c["key"], {})
        rows.append({"key": c["key"], "job_id": c["job_id"], "expected": c["expected"],
                     "predicted": r.get("predicted"), "score": r.get("score")})
    return rows


def build_run(label: str, cases: list[dict], results: dict, mode: str, extractions: Path | None,
              stability_runs: dict | None = None, total_seconds: float = 0.0) -> dict:
    import matching_engine as me

    in_scope = {c["key"] for c in cases}
    scored = [r for k, r in results.items() if k in in_scope and r.get("predicted")]
    errors = [f"{k}: {v['error']}" for k, v in results.items() if k in in_scope and v.get("error")]
    seconds = [r["seconds"] for r in scored if r.get("seconds") is not None]
    try:
        import ai_resume_extractor as ex
        import job_description_analyzer as jd
        prompts = {"resume": ex.PROMPT_VERSION, "job": jd.PROMPT_VERSION}
        llm = {"groq": ex.GROQ_MODEL, "gemini": ex.GEMINI_MODEL}
    except Exception:
        prompts, llm = {}, {}
    metrics = mm.all_matching_metrics(metric_rows(cases, results))
    ext = extraction_scores(extractions, cases)
    if ext:
        metrics["extraction"] = ext
    if stability_runs:
        per_case = {k: stability.case_stability(v) for k, v in stability_runs.items()}
        metrics["stability"] = stability.summarize(per_case)
        metrics["stability"]["per_case"] = per_case
    return {
        "meta": {
            "label": label, "mode": mode, "date": datetime.now().isoformat(timespec="seconds"),
            "git_commit": _git_commit(), "dataset": DATASET_NAME,
            "cases_total": len(cases), "cases_scored": len(scored),
            "llm_models": llm, "prompt_versions": prompts, "embedding_model": me.MODEL_NAME,
            "weights": me.WEIGHTS,
            "thresholds": {"acceptance": me.ACCEPTANCE_THRESHOLD, "skill_match": me.SKILL_MATCH_THRESHOLD,
                           "skill_review": me.SKILL_REVIEW_THRESHOLD, "responsibility": me.RESPONSIBILITY_THRESHOLD,
                           "relevance_full_credit": me.RELEVANCE_FULL_CREDIT},
            "total_seconds": round(total_seconds, 1),
            "mean_case_seconds": round(sum(seconds) / len(seconds), 2) if seconds else None,
            "errors": errors,
        },
        "metrics": metrics,
        "cases": {c["key"]: {**results.get(c["key"], {}), "expected": c["expected"], "language": c["language"]} for c in cases},
    }


# ---------------------------------------------------------------- main

def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", choices=["live", "replay", "metrics"], default="replay")
    ap.add_argument("--label", default="run")
    ap.add_argument("--language", default="en", help="en keeps English CVs with English jobs; empty runs every case")
    ap.add_argument("--only", default="", help="comma list of case keys, e.g. F01-J1,F02-J1")
    ap.add_argument("--extractions", default="", help="folder of saved extractions (replay) ")
    ap.add_argument("--save-extractions", default="", help="folder to save extractions into (live)")
    ap.add_argument("--repeat", type=int, default=1, help="live only: run each case this many times and measure stability")
    ap.add_argument("--pause", type=float, default=30, help="seconds between live calls (provider rate limits)")
    ap.add_argument("--before", default="", help="a run file to compare with")
    ap.add_argument("--run", default="", help="metrics mode: a run file or the old results json")
    ap.add_argument("--out-dir", default=str(REPORTS))
    ap.add_argument("--mlflow", action="store_true", help="also log this run to MLflow (optional, local files)")
    a = ap.parse_args()

    cases = load_cases(a.language, a.only)
    results: dict = {}
    stab_runs: dict = {}
    started = time.monotonic()
    extractions = Path(a.save_extractions or a.extractions) if (a.save_extractions or a.extractions) else None

    if a.mode == "metrics":
        raw = json.loads(Path(a.run).read_text(encoding="utf-8"))
        results = raw.get("cases", raw)
    elif a.mode == "replay":
        if not extractions:
            sys.exit("replay needs --extractions")
        for c in cases:
            try:
                results[c["key"]] = run_replay_case(extractions, c["cv_id"], c["job_id"])
            except Exception as e:
                results[c["key"]] = {"error": re.sub(r"\s+", " ", str(e))[:200]}
    else:
        save = Path(a.save_extractions) if a.save_extractions else None
        try:
            for c in cases:
                runs = []
                for i in range(max(1, a.repeat)):
                    try:
                        jd = gold.job_text(DATASET / "jobs" / f"{c['job_id']}.txt")
                        runs.append(run_live_case(find_cv(c["cv_id"]), jd, save if i == 0 else None, c["cv_id"], c["job_id"]))
                    except RateLimited as e:
                        raise
                    except Exception as e:
                        runs.append({"error": re.sub(r"\s+", " ", str(e))[:200]})
                    print(c["key"], f"run {i + 1}", runs[-1].get("status") or runs[-1].get("error"), flush=True)
                    time.sleep(a.pause)
                results[c["key"]] = next((r for r in runs if r.get("predicted")), runs[0])
                if a.repeat > 1:
                    stab_runs[c["key"]] = runs
        except RateLimited as e:
            print(f"STOPPED: a provider is rate limited ({e}). Partial results are kept; nothing was retried.")

    run = build_run(a.label, cases, results, a.mode, extractions if a.mode != "metrics" else None,
                    stab_runs or None, time.monotonic() - started)
    before = json.loads(Path(a.before).read_text(encoding="utf-8")) if a.before else None
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{a.label}.json").write_text(json.dumps(run, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / f"{a.label}.md").write_text(report.to_markdown(run, before), encoding="utf-8")
    print(report.to_markdown(run, before))
    if a.mlflow:
        from evaluation import mlflow_tracking
        rid = mlflow_tracking.log_run(run)
        print(f"MLflow run: {rid}")
    print(f"Saved {out / (a.label + '.json')} and {out / (a.label + '.md')}")


if __name__ == "__main__":
    main()
