"""Write review_sample.md: ten gold answers for independent review, with no model output.

The sample is generated from the frozen gold files so it cannot drift from them.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

D = Path(__file__).resolve().parent


def cv_gold(cv_id: str) -> dict:
    return json.loads((D / "gold" / f"cv_{cv_id}.json").read_text(encoding="utf-8"))


def job_gold(job_id: str) -> dict:
    return json.loads((D / "gold" / f"job_{job_id}.json").read_text(encoding="utf-8"))


def cv_text(cv_id: str) -> str:
    return (D / "cvs" / f"{cv_id}.txt").read_text(encoding="utf-8")


def job_text(job_id: str) -> str:
    return (D / "jobs" / f"{job_id}.txt").read_text(encoding="utf-8")


def months(value):
    if value is None:
        return "no single number (the dates do not support one)"
    return f"{value} months ({value / 12:.1f} years)"


def plural(count: int, word: str) -> str:
    return f"{count} {word}" + ("" if count == 1 else "s")


def main() -> None:
    cases = {r["case_id"]: r for r in csv.DictReader((D / "cases.csv").open(encoding="utf-8"))}
    out = [
        "# Ten expected answers for independent review", "",
        "These are gold answers only. No model output and no score appears here, so the review is of the",
        "expected answers themselves. Each item shows the text it is written from, then what we recorded as correct.",
        "If an answer looks wrong, say which item and why; the label is changed in its own commit before the next run.", "",
    ]

    def section(number: int, title: str, body: str) -> None:
        out.extend([f"## {number}. {title}", "", body.strip(), ""])

    gold = cv_gold("C01")
    body = ["Text (the whole employment history is one paragraph):", "", "```", cv_text("C01").strip(), "```", "",
            "Expected experience entries:", ""]
    for entry in gold["experience"]:
        body.append(f"- {entry['title']} at {entry['company']}, dates as written \"{entry['dates']}\", {months(entry['months'])}")
    body += ["", f"Expected total: {months(gold['total_months'])}.", "",
             "Why: the two jobs do not overlap, and the open end runs to the last completed month before the reference month (Nov 2026)."]
    section(1, "CV C01: dates inside a single paragraph", "\n".join(body))

    gold = cv_gold("C02")
    body = ["Expected experience entries:", ""]
    for entry in gold["experience"]:
        tag = " (season, counted as its three calendar months)" if entry["approximate"] else ""
        body.append(f"- {entry['title']} at {entry['company']}, \"{entry['dates']}\", {months(entry['months'])}{tag}")
    body += ["", f"Expected total: {months(gold['total_months'])}.", "",
             "Why: Summer 2022 is Jun-Aug and Fall 2021 is Sep-Nov, three months each. This is an approximation and the CV does not give the exact months."]
    section(2, "CV C02: season dates", "\n".join(body))

    gold = cv_gold("C03")
    body = ["Text of the experience section:", "", "```",
            "\n".join(cv_text("C03").split("EXPERIENCE")[1].split("SKILLS")[0]).strip(), "```", "",
            "Expected experience entries:", ""]
    for entry in gold["experience"]:
        body.append(f"- {entry['title']} at {entry['company']}, \"{entry['dates']}\", {months(entry['months'])}")
    body += ["", "Expected total: no single number.", "",
             "Why: \"2020 - unknown\" has no readable end date, and the second entry carries no dates at all. The CV does not support one experience figure, so the expected answer says the dates are unreadable instead of guessing."]
    section(3, "CV C03: dates that cannot be read", "\n".join(body))

    gold = cv_gold("C05")
    body = ["Expected experience entries:", ""]
    for entry in gold["experience"]:
        body.append(f"- {entry['title']} at {entry['company']}, \"{entry['dates']}\", {months(entry['months'])}")
    body += ["", f"Expected total: {months(gold['total_months'])} (the union of the two, so the overlap counts once).", "",
             "Why: the consultancy started in the same month as the full-time role, so adding the two entries would count those months twice."]
    section(4, "CV C05: two jobs that overlap", "\n".join(body))

    case = cases["C09-J12"]
    body = ["Expected education entry:", "", "```",
            "\n".join(cv_text("C09").split("EDUCATION")[1].split("EXPERIENCE")[0]).strip(), "```", "",
            "The job (J12) asks for:", "", "> Bachelor's degree in computer science or a related field", "",
            f"Expected answer for this case: **{case['expected_education_answer']}** ({case['note']})", "",
            "Why: a diploma is one level below a bachelor's degree, so the requirement is not met, even though the person has the frontend skills."]
    section(5, "CV C09 against J12: a diploma against a degree requirement", "\n".join(body))

    gold = job_gold("J9")
    body = ["Job text:", "", "```", job_text("J9").strip(), "```", "", "Expected extraction:", ""]
    for key in ("required_skills", "preferred_skills", "responsibilities", "experience_requirements", "education_requirements"):
        body.append(f"- **{key}**: " + ("; ".join(gold[key]) if gold[key] else "(none)"))
    body += ["", "Why: \"Power BI or Tableau\" is one requirement written as an alternative, so it stays one item. \"3+ years in an analyst role\" is an experience requirement, not a skill."]
    section(6, "Job J9: required and preferred skills, responsibilities, requirements", "\n".join(body))

    gold = job_gold("J11")
    body = ["Expected extraction:", ""]
    for key in ("responsibilities", "required_skills", "preferred_skills", "experience_requirements", "education_requirements"):
        body.append(f"- **{key}**: " + ("; ".join(gold[key]) if gold[key] else "(none)"))
    body += ["", "Why: the two items under \"Nice to have\" are preferences, not requirements. Education is a preference here (\"preferred\"), and the four years are an experience requirement."]
    section(7, "Job J11: separating preferences from requirements", "\n".join(body))

    for number, case_id in ((8, "C08-J5"), (9, "C11-J9"), (10, "F22-J11")):
        case = cases[case_id]
        gold_cv, gold_job = cv_gold(case["cv_id"]), job_gold(case["job_id"])
        snippet = gold_cv.get("summary") or " · ".join(
            line.strip() for line in cv_text(case["cv_id"]).splitlines()[:3] if line.strip())
        body = [f"CV: {snippet}", "", f"- Skills on the CV: {', '.join(gold_cv['skills'][:10])}"]
        if gold_cv.get("experience"):
            body.append(f"- Experience: {months(gold_cv['total_months'])} across "
                        f"{plural(len(gold_cv['experience']), 'entry')}")
        if gold_cv.get("projects"):
            body.append(f"- Projects: {', '.join(p.get('name', '') for p in gold_cv['projects'])}")
        if gold_cv.get("education"):
            first = gold_cv["education"][0]
            body.append(f"- Education: {first.get('degree') or first.get('degree_line')}")
        asks = ", ".join(gold_job["required_skills"])
        if gold_job.get("required_years"):
            asks += f"; {gold_job['required_years']}+ years"
        if gold_job.get("education_requirements"):
            asks += f"; {gold_job['education_requirements'][0]}"
        body += ["", f"Job asks for: {asks}", "",
                 f"Expected verdict: **{case['expected_verdict']}**", "", f"Why: {case['note']}"]
        section(number, f"Case {case_id}: expected verdict", "\n".join(body))

    (D / "review_sample.md").write_text("\n".join(out).rstrip() + "\n", encoding="utf-8")
    print("wrote review_sample.md")


if __name__ == "__main__":
    main()
