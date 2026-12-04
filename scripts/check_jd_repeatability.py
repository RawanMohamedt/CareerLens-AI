"""
Run the same job description through the analyzer N times and report how many
different skill lists and scores come out.

Usage:  python scripts/check_jd_repeatability.py job_description.txt 5
Needs GROQ_API_KEY and/or GEMINI_API_KEY in the environment. Optional third
argument: a CV JSON file (same shape as tests/fixtures/uiux_cv_student.json)
to also compare the final score.
"""
import json
import sys
from collections import Counter

from job_description_analyzer import analyze_job_description


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "job_description.txt"
    runs = int(sys.argv[2]) if len(sys.argv) > 2 else 5
    cv = json.load(open(sys.argv[3], encoding="utf-8")) if len(sys.argv) > 3 else None
    text = open(path, encoding="utf-8").read()

    lists, scores = Counter(), Counter()
    for i in range(runs):
        job = analyze_job_description(text)
        key = json.dumps(job.get("required_skills", []), ensure_ascii=False)
        lists[key] += 1
        line = f"run {i + 1}: {len(job.get('required_skills', []))} required skills ({job.get('provider')})"
        if cv is not None:
            from matching_engine import match_cv_to_job
            score = match_cv_to_job(cv, job)["overall_score"]
            scores[score] += 1
            line += f", score {score}"
        print(line)

    print(f"\nDistinct required-skill lists: {len(lists)} of {runs} runs")
    if cv is not None:
        print(f"Distinct scores: {len(scores)} {dict(scores)}")


if __name__ == "__main__":
    main()
