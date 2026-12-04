"""Phase 0 offline evaluation: what can be measured without calling a model provider.

No provider key is read and no network call is made. The embedding model is the
local sentence-transformers model already cached on the machine, and the
production matching code runs exactly as it ships.

What it measures, and from what:

1. Job description lists, deterministic path: the production text reader
   (jd_structure.parse_job_structure) against the gold lists. This is the path
   the app uses whenever the job text has headings.
2. Skill matching, pair level: the production skill matcher on the labeled
   pairs (datasets/v1/skill_pairs.csv), reported as a 3x3 table of
   same/related/different against matched/review/missing.
3. Responsibility matching, pair level: the production responsibility matcher
   on the labeled pairs, at the shipped threshold.
4. Oracle ceiling: the production matcher fed perfect extractions built from the
   gold files. This separates matching quality from extraction quality: the gap
   between this and a live run is the extraction loss.
5. Education and experience answers, case level: the production answers against
   the gold answers frozen in datasets/v2/cases.csv.
6. Date reading: the production date reader against the gold months, including
   the season, year-only, one-month and unreadable cases.

Usage
  python3 evaluation/run_offline.py [--dataset v2] [--out-dir evaluation/reports]
"""
from __future__ import annotations

import argparse
import csv
import re
import importlib.util
import json
import os
import sys
from datetime import date
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

import extraction_metrics as xm  # noqa: E402
import matching_metrics as mm  # noqa: E402
import jd_structure  # noqa: E402
import matching_engine as me  # noqa: E402

REFERENCE_DATE = date(2026, 12, 1)  # fixed: the gold "Present" ends before this month


def load_build_module(dataset: str):
    path = HERE / "datasets" / dataset / "build_v2.py"
    spec = importlib.util.spec_from_file_location(f"build_{dataset}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ---------------------------------------------------------------- 1. job lists

def job_list_extraction(dataset_dir: Path, build) -> dict:
    golds = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((dataset_dir / "gold").glob("job_*.json"))]
    per_job, per_job_no_heading = [], []
    details = []
    for gold in golds:
        text = (dataset_dir / gold["file"]).read_text(encoding="utf-8")
        predicted = jd_structure.parse_job_structure(text)
        scored = {
            "required_skills": xm.prf(predicted.get("required_skills") or [],
                                      gold.get("required_skills") or [], key=xm._skill_key),
            "preferred_skills": xm.prf(predicted.get("preferred_skills") or [],
                                       gold.get("preferred_skills") or [], key=xm._skill_key),
            "responsibilities": xm.prf(predicted.get("responsibilities") or [],
                                       gold.get("responsibilities") or []),
            "experience_requirements": xm.prf(predicted.get("experience_requirements") or [],
                                              gold.get("experience_requirements") or []),
            "education_requirements": xm.prf(predicted.get("education_requirements") or [],
                                             gold.get("education_requirements") or []),
        }
        entry = {"job_id": gold["job_id"], "has_headings": gold.get("has_headings", True), "fields": scored}
        details.append(entry)
        (per_job if gold.get("has_headings", True) else per_job_no_heading).append(scored)
    # Second view: the reader keeps the "Experience:" / "Education:" label inside
    # the item it returns. Strip that label before comparing, so the report shows
    # label noise separately from wrong content.
    per_job_stripped = []
    for gold in golds:
        if not gold.get("has_headings", True):
            continue
        text = (dataset_dir / gold["file"]).read_text(encoding="utf-8")
        predicted = jd_structure.parse_job_structure(text)

        def strip(items):
            return [re.sub(r"^(?:experience|education)\s*:?\s*", "", str(i), flags=re.I) for i in items or []]

        per_job_stripped.append({
            "required_skills": xm.prf(strip(predicted.get("required_skills")), gold.get("required_skills") or [], key=xm._skill_key),
            "preferred_skills": xm.prf(strip(predicted.get("preferred_skills")), gold.get("preferred_skills") or [], key=xm._skill_key),
            "responsibilities": xm.prf(strip(predicted.get("responsibilities")), gold.get("responsibilities") or []),
            "experience_requirements": xm.prf(strip(predicted.get("experience_requirements")), gold.get("experience_requirements") or []),
            "education_requirements": xm.prf(strip(predicted.get("education_requirements")), gold.get("education_requirements") or []),
        })
    return {
        "jobs": len(golds),
        "headings": xm.aggregate(per_job) if per_job else {},
        "headings_label_stripped": xm.aggregate(per_job_stripped) if per_job_stripped else {},
        "no_headings": xm.aggregate(per_job_no_heading) if per_job_no_heading else {},
        "per_job": details,
    }


# ---------------------------------------------------------------- 2. skill pairs

PAIR_EXPECTED = {"same": "matched", "related": "review", "different": "missing"}


def skill_pair_metrics(dataset_dir: Path) -> dict:
    path = dataset_dir.parent / "v1" / "skill_pairs.csv"
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    confusion = {e: {p: 0 for p in ("matched", "review", "missing")} for e in ("same", "related", "different")}
    errors = []
    for row in rows:
        res = me.evaluate_skills_match([row["cv_skill"]], [row["requirement"]])
        req = row["requirement"]
        if req in (res.get("matched_required_skills") or []):
            status = "matched"
        elif req in (res.get("review_required_skills") or []):
            status = "review"
        else:
            status = "missing"
        confusion[row["label"]][status] += 1
        expected = PAIR_EXPECTED[row["label"]]
        if status != expected:
            errors.append({"cv_skill": row["cv_skill"], "requirement": row["requirement"],
                           "label": row["label"], "expected": expected, "got": status})
    total = sum(sum(v.values()) for v in confusion.values())
    correct = sum(confusion[e][PAIR_EXPECTED[e]] for e in confusion)
    # Binary view: only a real match counts as a positive prediction.
    tp = confusion["same"]["matched"]
    fp = confusion["related"]["matched"] + confusion["different"]["matched"]
    fn = confusion["same"]["review"] + confusion["same"]["missing"]
    tn = total - tp - fp - fn
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {
        "pairs": total,
        "three_way_accuracy": round(correct / total, 3) if total else 0.0,
        "confusion": confusion,
        "binary": {
            "positive": "a pair labelled same is a match",
            "precision": round(precision, 3), "recall": round(recall, 3),
            "f1": round(2 * precision * recall / (precision + recall), 3) if precision + recall else 0.0,
            "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        },
        "wrong_matches": [e for e in errors if e["label"] == "different" and e["got"] == "matched"],
        "same_called_review": [e for e in errors if e["label"] == "same" and e["got"] == "review"],
        "same_missed": [e for e in errors if e["label"] == "same" and e["got"] == "missing"],
        "related_dropped": [e for e in errors if e["label"] == "related" and e["got"] == "missing"],
        "all_errors": errors,
    }


# ---------------------------------------------------------------- 3. responsibility pairs

def responsibility_pair_metrics(dataset_dir: Path) -> dict:
    path = dataset_dir.parent / "v1" / "responsibility_pairs.csv"
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    tp = fp = fn = tn = 0
    errors = []
    for row in rows:
        res = me.evaluate_responsibilities_match([row["cv_line"]], [], [row["job_responsibility"]])
        matched = bool(res.get("matched_responsibilities"))
        expected = row["label"] == "match"
        if matched and expected:
            tp += 1
        elif matched and not expected:
            fp += 1
            errors.append({"cv_line": row["cv_line"], "job_responsibility": row["job_responsibility"],
                           "expected": "no match", "got": "match"})
        elif expected and not matched:
            fn += 1
            errors.append({"cv_line": row["cv_line"], "job_responsibility": row["job_responsibility"],
                           "expected": "match", "got": "no match"})
        else:
            tn += 1
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {
        "pairs": len(rows), "threshold": me.RESPONSIBILITY_THRESHOLD,
        "precision": round(precision, 3), "recall": round(recall, 3),
        "f1": round(2 * precision * recall / (precision + recall), 3) if precision + recall else 0.0,
        "tp": tp, "fp": fp, "fn": fn, "tn": tn, "errors": errors,
    }


# ---------------------------------------------------------------- 4. oracle ceiling

def gold_cv_input(dataset_dir: Path, cv_gold: dict) -> dict:
    """A pipeline-shaped CV built from the gold file, as if extraction were perfect."""
    education = []
    for e in cv_gold.get("education") or []:
        if isinstance(e, dict):
            education.append({
                "degree": e.get("degree") or e.get("degree_line"),
                "institution": e.get("institution"),
                "dates": e.get("dates"),
                "grade": e.get("grade"),
            })
        else:
            education.append({"degree": str(e)})
    experience = []
    for e in cv_gold.get("experience") or []:
        experience.append({
            "title": e.get("title"), "company": e.get("company"),
            "dates": e.get("dates"), "description": e.get("description") or [],
        })
    projects = [{"name": p.get("name"), "description": p.get("bullets") or p.get("description") or []}
                for p in cv_gold.get("projects") or []]
    certifications = [{"name": c.get("name")} for c in cv_gold.get("certifications") or []]
    text = (dataset_dir / cv_gold["file"]).read_text(encoding="utf-8")
    return {
        "ai_extracted_info": {
            "skills": cv_gold.get("skills") or [],
            "soft_skills": cv_gold.get("soft_skills") or [],
            "education": education, "experience": experience,
            "projects": projects, "certifications": certifications,
        },
        "cleaned_text": text, "contact_info": {},
    }


def gold_job_input(job_gold: dict) -> dict:
    return {
        "job_title": job_gold.get("job_title"),
        "career_field": job_gold.get("career_field"),
        "seniority_level": job_gold.get("seniority_level"),
        "required_skills": job_gold.get("required_skills") or [],
        "preferred_skills": job_gold.get("preferred_skills") or [],
        "responsibilities": job_gold.get("responsibilities") or [],
        "experience_requirements": job_gold.get("experience_requirements") or [],
        "education_requirements": job_gold.get("education_requirements") or [],
    }


def education_answer(edu_res: dict, job_gold: dict, build) -> str:
    # The app's own scale: 1 bachelor, 2 master, 3 doctorate, 0 unknown.
    required = max((me.get_degree_level(r) for r in job_gold.get("education_requirements") or []), default=0)
    status = edu_res.get("candidate_education_status")
    level = edu_res.get("detected_candidate_degree_level") or 0
    if not required:
        return "not_required"
    if status in (me.EDUCATION_IN_PROGRESS, me.EDUCATION_EXPECTED):
        return "partial"
    if status == me.EDUCATION_UNKNOWN or not level:
        return "unknown"
    return "meets" if level >= required else "below"


def experience_answer(exp_res: dict, job_gold: dict) -> str:
    required = job_gold.get("required_years") or 0
    if not required:
        return "not_required"
    source = exp_res.get("experience_years_source")
    years = exp_res.get("candidate_years") or 0
    if source == "none":
        return "unreadable"
    return "meets" if years * 12 >= required * 12 - 0.5 else "short"


def boundary_case(cv_gold: dict, job_gold: dict, labels: list[dict], build) -> tuple[bool, list[str]]:
    """Is this case sitting on a line the gold itself cannot settle?

    Decided from the gold facts only, before any prediction is looked at:
    the months are within three of the line the job draws, or the CV is one
    degree level below (or short of finished) against a stated requirement, so
    how much credit it earns is a weights question the gold does not answer.
    """
    reasons = []
    required = job_gold.get("required_years") or 0
    months = cv_gold.get("total_months")
    if required and months is not None and abs(months - required * 12) <= 3:
        reasons.append(f"experience within 3 months of the {required}-year line")
    answer = build.expected_education_answer(cv_gold, job_gold)
    if answer in ("below", "partial"):
        reasons.append(f"education answer is {answer}")
    return bool(reasons), reasons


def oracle_run(dataset_dir: Path, cases: list[dict], build) -> dict:
    rows, per_case, boundary_cases = [], {}, {}
    edu_agree = exp_agree = 0
    edu_errors, exp_errors, skill_errors = [], [], []
    skill_tp = skill_fp = skill_fn = 0
    labels = list(csv.DictReader((dataset_dir / "gold" / "skill_match_labels.csv").open(encoding="utf-8")))
    labels_by_pair: dict[tuple[str, str], list[dict]] = {}
    for row in labels:
        labels_by_pair.setdefault((row["cv_id"], row["job_id"]), []).append(row)

    for case in cases:
        cv_gold = json.loads((dataset_dir / "gold" / f"cv_{case['cv_id']}.json").read_text(encoding="utf-8"))
        job_gold = json.loads((dataset_dir / "gold" / f"job_{case['job_id']}.json").read_text(encoding="utf-8"))
        match = me.match_cv_to_job(gold_cv_input(dataset_dir, cv_gold), gold_job_input(job_gold))
        predicted = mm.STATUS_TO_CLASS.get(match.get("status"))
        pair_labels = labels_by_pair.get((case["cv_id"], case["job_id"]), [])
        is_boundary, boundary_reasons = boundary_case(cv_gold, job_gold, pair_labels, build)
        rows.append({"key": case["case_id"], "job_id": case["job_id"],
                     "expected": case["expected_verdict"], "predicted": predicted,
                     "score": match.get("matching_score"), "boundary": is_boundary,
                     "source": case.get("source", "")})
        if is_boundary:
            boundary_cases[case["case_id"]] = boundary_reasons

        breakdown = match.get("breakdown") or {}
        edu_res = breakdown.get("education") or {}
        exp_res = breakdown.get("experience") or {}
        got_edu = education_answer(edu_res, job_gold, build)
        got_exp = experience_answer(exp_res, job_gold)
        edu_agree += got_edu == case["expected_education_answer"]
        exp_agree += got_exp == case["expected_experience_answer"]
        if got_edu != case["expected_education_answer"]:
            edu_errors.append({"case": case["case_id"], "expected": case["expected_education_answer"],
                               "got": got_edu, "status": edu_res.get("candidate_education_status"),
                               "level": edu_res.get("detected_candidate_degree_level")})
        if got_exp != case["expected_experience_answer"]:
            exp_errors.append({"case": case["case_id"], "expected": case["expected_experience_answer"],
                               "got": got_exp, "candidate_years": exp_res.get("candidate_years"),
                               "source": exp_res.get("experience_years_source")})

        skills_res = breakdown.get("skills") or {}
        predicted_matched = {str(s).lower() for s in skills_res.get("matched_required_skills") or []}
        matched_with = {
            str(e.get("requirement", "")).lower(): e.get("matched_with", "")
            for e in skills_res.get("skill_explanations") or []
        }
        for label in labels_by_pair.get((case["cv_id"], case["job_id"]), []):
            got = "matched" if label["requirement"].lower() in predicted_matched else "missing"
            if label["expected"] == "matched" and got == "matched":
                skill_tp += 1
            elif label["expected"] == "missing" and got == "matched":
                skill_fp += 1
                skill_errors.append({"case": case["case_id"], "kind": "wrong match",
                                     "requirement": label["requirement"],
                                     "cv_skill": matched_with.get(label["requirement"].lower(), "")})
            elif label["expected"] == "matched" and got == "missing":
                skill_fn += 1
                skill_errors.append({"case": case["case_id"], "kind": "missed match",
                                     "requirement": label["requirement"],
                                     "cv_skill": label["matched_with"] or ""})
        per_case[case["case_id"]] = {
            "score": match.get("matching_score"), "status": match.get("status"),
            "sub_scores": match.get("sub_scores"),
            "review_skills": skills_res.get("review_required_skills") or [],
            "missing_skills": skills_res.get("missing_required_skills") or [],
            "experience_years_source": exp_res.get("experience_years_source"),
            "experience_notes": exp_res.get("experience_notes") or [],
        }

    precision = skill_tp / (skill_tp + skill_fp) if skill_tp + skill_fp else 0.0
    recall = skill_tp / (skill_tp + skill_fn) if skill_tp + skill_fn else 0.0
    by_source = {}
    for source in ("v1", "v2"):
        subset = [r for r in rows if r.get("source") == source]
        if subset:
            by_source[source] = {"cases": len(subset), "verdict": mm.verdict_metrics(subset)}
    settled = [r for r in rows if not r["boundary"]]
    settled_metrics = mm.verdict_metrics(settled)
    baseline_path = dataset_dir.parent / "v1" / "baseline_results_v0.json"
    baseline_agree = None
    if baseline_path.is_file():
        stored = json.loads(baseline_path.read_text(encoding="utf-8"))
        compared = [(r, stored.get(r["key"])) for r in rows if r["key"] in stored]
        same = sum(1 for r, s in compared if s and s.get("predicted") == r["predicted"])
        baseline_agree = {
            "cases": len(compared), "same_class": same,
            "agreement": round(same / len(compared), 3) if compared else None,
            "changed": [r["key"] for r, s in compared if s and s.get("predicted") != r["predicted"]],
        }
    return {
        "matching": mm.all_matching_metrics(rows),
        "settled": {"cases": len(settled), "verdict": settled_metrics},
        "by_source": by_source,
        "boundary_cases": boundary_cases,
        "vs_stored_baseline": baseline_agree,
        "cases": len(rows),
        "education": {"agreement": round(edu_agree / len(cases), 3), "errors": edu_errors},
        "experience": {"agreement": round(exp_agree / len(cases), 3), "errors": exp_errors},
        "skill_matching": {
            "precision": round(precision, 3), "recall": round(recall, 3),
            "f1": round(2 * precision * recall / (precision + recall), 3) if precision + recall else 0.0,
            "tp": skill_tp, "fp": skill_fp, "fn": skill_fn, "errors": skill_errors,
        },
        "per_case": per_case,
    }


# ---------------------------------------------------------------- 5. date reading

def date_metrics(dataset_dir: Path) -> dict:
    entries = []
    for path in sorted((dataset_dir / "gold").glob("cv_*.json")):
        gold = json.loads(path.read_text(encoding="utf-8"))
        for e in gold.get("experience") or []:
            if not e.get("dates"):
                continue
            parsed = me.parse_date_range(e["dates"], today=REFERENCE_DATE)
            months = (parsed[1] - parsed[0]) if parsed else None
            entries.append({
                "cv_id": gold["cv_id"], "dates": e["dates"], "gold_months": e.get("months"),
                "app_months": months, "approximate": e.get("approximate", False),
                "ambiguous": e.get("ambiguous", False),
                "ok": months == e.get("months"),
            })
    exact = sum(1 for e in entries if e["ok"])
    mismatches = [e for e in entries if not e["ok"]]
    strict = [e for e in entries if not e["ambiguous"]]
    return {
        "entries": len(entries),
        "exact": exact,
        "accuracy": round(exact / len(entries), 3) if entries else 0.0,
        "accuracy_unambiguous": round(sum(1 for e in strict if e["ok"]) / len(strict), 3) if strict else 0.0,
        "unambiguous_entries": len(strict),
        "season_entries": [e for e in entries if e["approximate"]],
        "mismatches": mismatches,
    }


# ---------------------------------------------------------------- report

def to_markdown(result: dict) -> str:
    lines = ["# Phase 0 offline evaluation (no model provider called)", ""]
    lines.append(f"- Dataset: {result['dataset']} ({result['cases']} cases, {result['cvs']} CVs, {result['jobs']} job texts)")
    lines.append(f"- Matching code: {result['git_commit']} (unchanged by this evaluation)")
    lines.append(f"- Embedding model: {me.MODEL_NAME} (local, offline)")
    lines.append(f"- Thresholds in use: skills {me.SKILL_MATCH_THRESHOLD}, review {me.SKILL_REVIEW_THRESHOLD}, "
                 f"responsibilities {me.RESPONSIBILITY_THRESHOLD}, acceptance {me.ACCEPTANCE_THRESHOLD}")
    lines.append(f"- Weights in use: {me.WEIGHTS}")
    lines.append("")

    job = result["job_lists"]
    lines += ["## 1. Job description lists, deterministic text reader", "",
              "Micro-averaged over the jobs whose text has headings. This is the path the app uses when the "
              "text has headings, and it needs no model.", "",
              "| field | precision | recall | F1 | predicted | gold | correct |", "|---|---|---|---|---|---|---|"]
    for field, s in job["headings"].items():
        lines.append(f"| {field} | {s['precision']} | {s['recall']} | {s['f1']} | {s['predicted']} | {s['gold']} | {s['correct']} |")
    if job.get("headings_label_stripped"):
        lines += ["", "Same jobs, with the leading \"Experience:\" / \"Education:\" label stripped from the "
                      "reader's items, so label noise is separated from wrong content:", "",
                  "| field | precision | recall | F1 | predicted | gold | correct |", "|---|---|---|---|---|---|---|"]
        for field, s in job["headings_label_stripped"].items():
            lines.append(f"| {field} | {s['precision']} | {s['recall']} | {s['f1']} | {s['predicted']} | {s['gold']} | {s['correct']} |")
    if job["no_headings"]:
        lines += ["", "Jobs without headings (the deterministic reader returns nothing by design; the app falls "
                      "back to the model there, which is a live-phase measurement):", "",
                  "| field | precision | recall | F1 | predicted | gold |", "|---|---|---|---|---|---|"]
        for field, s in job["no_headings"].items():
            lines.append(f"| {field} | {s['precision']} | {s['recall']} | {s['f1']} | {s['predicted']} | {s['gold']} |")

    sp = result["skill_pairs"]
    lines += ["", "## 2. Skill matching on labeled pairs", "",
              f"{sp['pairs']} pairs, labels fixed before the run. Three-way table (rows expected, columns got):", "",
              "| expected | matched | review | missing |", "|---|---|---|---|"]
    for label, row in sp["confusion"].items():
        lines.append(f"| {label} | {row['matched']} | {row['review']} | {row['missing']} |")
    b = sp["binary"]
    lines += ["", f"Binary view (a pair labelled *same* is the positive class): precision {b['precision']}, "
                  f"recall {b['recall']}, F1 {b['f1']} (tp {b['tp']}, fp {b['fp']}, fn {b['fn']}, tn {b['tn']}).",
              f"Three-way accuracy: {sp['three_way_accuracy']}."]
    if sp["wrong_matches"]:
        lines += ["", "Pairs labelled *different* that the matcher called a match (false positives):", ""]
        for e in sp["wrong_matches"]:
            lines.append(f"- \"{e['cv_skill']}\" vs \"{e['requirement']}\"")
    if sp["same_called_review"]:
        lines += ["", "Real matches the matcher sent to review instead of matching (uncertain, kept for a human):", ""]
        for e in sp["same_called_review"]:
            lines.append(f"- \"{e['cv_skill']}\" vs \"{e['requirement']}\"")
    if sp["same_missed"]:
        lines += ["", "Real matches the matcher missed completely (false negatives):", ""]
        for e in sp["same_missed"]:
            lines.append(f"- \"{e['cv_skill']}\" vs \"{e['requirement']}\"")
    if sp["related_dropped"]:
        lines += ["", "Related pairs dropped instead of kept for review:", ""]
        for e in sp["related_dropped"]:
            lines.append(f"- \"{e['cv_skill']}\" vs \"{e['requirement']}\"")

    rp = result["responsibility_pairs"]
    lines += ["", "## 3. Responsibility matching on labeled pairs", "",
              f"{rp['pairs']} pairs at the shipped threshold {rp['threshold']}: precision {rp['precision']}, "
              f"recall {rp['recall']}, F1 {rp['f1']} (tp {rp['tp']}, fp {rp['fp']}, fn {rp['fn']}, tn {rp['tn']})."]
    for e in rp["errors"]:
        lines.append(f"- expected {e['expected']}, got {e['got']}: \"{e['cv_line']}\" vs \"{e['job_responsibility']}\"")

    oc = result["oracle"]
    m = oc["matching"]["verdict"]
    lines += ["", "## 4. Oracle ceiling: matcher fed perfect extractions", "",
              "This is the matcher alone. The difference between these numbers and a live run is what "
              "extraction costs.", "",
              f"- Cases: {oc['cases']}",
              f"- Verdict accuracy: {m['correct']}/{m['scored']} = {m['accuracy']}",
              f"- Macro F1: {m['macro_f1']}, within one step: {m['within_one_step']}/{m['scored']}",
              f"- False accepts (non-fit called suitable): {len(m['false_accepts'])} {m['false_accepts']}",
              f"- False rejects (fit called not suitable): {len(m['false_rejects'])} {m['false_rejects']}",
              f"- AUC suitable vs rest: {oc['matching']['separation']['auc_suitable_vs_rest']}, "
              f"ranking agreement: {oc['matching']['ranking']['pairwise_agreement']}",
              "", "| class | precision | recall | F1 | support |", "|---|---|---|---|---|"]
    for cls, s in m["per_class"].items():
        lines.append(f"| {cls} | {s['precision']} | {s['recall']} | {s['f1']} | {s['support']} |")
    lines += ["", "Confusion table (rows expected, columns predicted):", "",
              "| expected | suitable | partial | not_suitable |", "|---|---|---|---|"]
    for label, row in m["confusion"].items():
        lines.append(f"| {label} | {row['suitable']} | {row['partial']} | {row['not_suitable']} |")
    if m["wrong"]:
        lines += ["", "Wrong verdicts: " + ", ".join(m["wrong"])]
    for source, data in oc.get("by_source", {}).items():
        v = data["verdict"]
        label = "carried from v1 (the same 24 cases as the 71% baseline)" if source == "v1" else "new v2 cases"
        lines.append(f"- {label}: {v['correct']}/{v['scored']} = {v['accuracy']} (macro F1 {v['macro_f1']})")

    st = oc["settled"]
    lines += ["", f"Cases the gold itself cannot settle (a stated rule: months within three of the "
                  f"line the job draws, or a degree below the one the job asks for): "
                  f"{len(oc['boundary_cases'])} of {oc['cases']}. On the other {st['cases']} cases the "
                  f"matcher scores {st['verdict']['correct']}/{st['verdict']['scored']} = "
                  f"{st['verdict']['accuracy']} (macro F1 {st['verdict']['macro_f1']}).", ""]
    for key, reasons in sorted(oc["boundary_cases"].items()):
        lines.append(f"- {key}: {'; '.join(reasons)}")

    vs = oc.get("vs_stored_baseline")
    if vs and vs["cases"]:
        lines += ["", f"Against the stored live baseline on the {vs['cases']} v1 cases: the same verdict "
                      f"class in {vs['same_class']} of {vs['cases']} ({vs['agreement']}). "
                      f"Different: {', '.join(vs['changed']) or 'none'}. The baseline ran live extractions "
                      f"on older code, so a difference can come from extraction, from the code, or from the "
                      f"model answering differently."]

    sm = oc["skill_matching"]
    lines += ["", "## 5. Skill matching at case level (oracle extractions)", "",
              f"Precision {sm['precision']}, recall {sm['recall']}, F1 {sm['f1']} "
              f"(tp {sm['tp']}, fp {sm['fp']}, fn {sm['fn']}) over the frozen per-case skill labels."]
    for e in sm["errors"][:40]:
        lines.append(f"- {e['kind']} in {e['case']}: requirement \"{e['requirement']}\", CV skill \"{e['cv_skill']}\"")

    lines += ["", "## 6. Education answers", "", f"Agreement with the gold answer: {oc['education']['agreement']}"]
    for e in oc["education"]["errors"]:
        lines.append(f"- {e['case']}: expected {e['expected']}, got {e['got']} "
                     f"(status {e['status']}, degree level {e['level']})")
    lines += ["", "## 7. Experience answers", "", f"Agreement with the gold answer: {oc['experience']['agreement']}"]
    for e in oc["experience"]["errors"]:
        lines.append(f"- {e['case']}: expected {e['expected']}, got {e['got']} "
                     f"(years {e['candidate_years']}, source {e['source']})")

    dm = result["dates"]
    lines += ["", "## 8. Date reading", "",
              f"{dm['entries']} dated entries. Exact month count: {dm['exact']}/{dm['entries']} = {dm['accuracy']}. "
              f"On the entries whose dates are not ambiguous: {dm['accuracy_unambiguous']} "
              f"({dm['unambiguous_entries']} entries).",
              "", "Season entries (the three-month approximation):", ""]
    for e in dm["season_entries"]:
        lines.append(f"- {e['cv_id']} \"{e['dates']}\": gold {e['gold_months']} months, app {e['app_months']}")
    if dm["mismatches"]:
        lines += ["", "Mismatches:", ""]
        for e in dm["mismatches"]:
            flag = " (ambiguous dates)" if e["ambiguous"] else ""
            lines.append(f"- {e['cv_id']} \"{e['dates']}\": gold {e['gold_months']} months, "
                         f"app {e['app_months']}{flag}")
    return "\n".join(lines) + "\n"


def git_commit() -> str:
    try:
        import subprocess
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                              capture_output=True, text=True, timeout=10).stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="v2")
    ap.add_argument("--out-dir", default=str(HERE / "reports"))
    args = ap.parse_args()

    dataset_dir = HERE / "datasets" / args.dataset
    build = load_build_module(args.dataset)
    cases = list(csv.DictReader((dataset_dir / "cases.csv").open(encoding="utf-8")))

    result = {
        "dataset": args.dataset,
        "cases": len(cases),
        "cvs": len(list((dataset_dir / "cvs").glob("*.txt"))),
        "jobs": len(list((dataset_dir / "jobs").glob("*.txt"))),
        "git_commit": git_commit(),
        "job_lists": job_list_extraction(dataset_dir, build),
        "skill_pairs": skill_pair_metrics(dataset_dir),
        "responsibility_pairs": responsibility_pair_metrics(dataset_dir),
        "oracle": oracle_run(dataset_dir, cases, build),
        "dates": date_metrics(dataset_dir),
    }

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "phase0-offline.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "phase0-offline.md").write_text(to_markdown(result), encoding="utf-8")

    m = result["oracle"]["matching"]["verdict"]
    st = result["oracle"]["settled"]
    print(f"cases {result['cases']}  oracle verdict accuracy {m['correct']}/{m['scored']} = {m['accuracy']}")
    print(f"non-boundary cases {st['cases']}  accuracy {st['verdict']['correct']}/{st['verdict']['scored']} "
          f"= {st['verdict']['accuracy']}  macro F1 {st['verdict']['macro_f1']}")
    for source, data in result["oracle"].get("by_source", {}).items():
        v = data["verdict"]
        print(f"  {source}: {v['correct']}/{v['scored']} = {v['accuracy']} macro F1 {v['macro_f1']}")
    vs = result["oracle"].get("vs_stored_baseline")
    if vs:
        print(f"vs stored baseline: same class {vs['same_class']}/{vs['cases']}")
    print(f"skill pairs: P {result['skill_pairs']['binary']['precision']} R {result['skill_pairs']['binary']['recall']} "
          f"F1 {result['skill_pairs']['binary']['f1']}")
    print(f"responsibility pairs: P {result['responsibility_pairs']['precision']} "
          f"R {result['responsibility_pairs']['recall']} F1 {result['responsibility_pairs']['f1']}")
    print(f"dates exact {result['dates']['exact']}/{result['dates']['entries']}")
    print(f"education agreement {result['oracle']['education']['agreement']}  "
          f"experience agreement {result['oracle']['experience']['agreement']}")
    print(f"wrote {out / 'phase0-offline.md'}")


if __name__ == "__main__":
    main()
