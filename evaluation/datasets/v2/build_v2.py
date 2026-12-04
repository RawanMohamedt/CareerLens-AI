"""Build evaluation dataset v2: English CVs, job texts, gold answers and the case list.

Everything here is fictional. The gold answers are written from the same
structured data that writes the CV and job text, so a gold answer can never
drift from the text it describes. Run it once, review the output, and commit
the generated files. From then on the gold files are the frozen ground truth:
nothing in the scoring code may rewrite them.

Usage
  python3 evaluation/datasets/v2/build_v2.py

Rules used to write the gold answers (documented so the labels can be checked):

- Months are counted inclusive: "Jan 2022 - Dec 2023" is 24 months.
- "Present" / "Current" ends at the last completed month before REFERENCE_MONTH
  (2026-11), fixed so the gold does not move with the calendar. The current
  month is still being worked, so it is not counted.
- A season is its three calendar months (Summer 2021 = Jun-Aug 2021). This is an
  approximation and is marked approximate=True on the entry.
- A year-only range counts from January of the first year to December of the
  year before the last one: "2020 - 2022" is 24 months. Year-only dates are
  imprecise, so those entries are marked ambiguous=True.
- Overlapping jobs are counted once: the gold total is the union of the months.
- An entry whose dates cannot be read gets months=None and makes the CV's total
  None, because the CV does not support a single number.
- Education level: school 1, diploma 2, bachelor 3, master 4, phd 5. A degree
  still in progress is "partial" when it would meet the requirement once
  finished, otherwise "below". When the job names a field (quantitative,
  computer science) and the degree is in another field, the answer is
  "partial": the level is met, the field is not.
- Expected experience answer: "unreadable" when the total is None, "meets" when
  the months reach the years the job asks for, "short" when they do not,
  "not_required" when the job asks for no years.
- Skill-match labels are derived from the gold skills and the gold required
  skills using skills_equivalents.csv, a hand-written table of the names the
  dataset itself uses (Node.js = NodeJS). They are expectations about the pair
  of lists, not about any particular matcher.
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
V1 = HERE.parent / "v1"
REFERENCE_MONTH = (2026, 12)

MONTH_NAMES = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}
SEASON_START = {"spring": 3, "summer": 6, "autumn": 9, "fall": 9, "winter": 12}
# Whole words only: "unknown" contains "now" but is not an end date.
PRESENT_RE = re.compile(r"\b(?:present|current|currently|now|ongoing|to\s*date)\b", re.I)

DEGREE_LEVEL = (
    (("phd", "ph.d", "doctorate"), 5),
    (("master", "m.sc", "msc", "mba", "meng"), 4),
    (("bachelor", "b.sc", "bsc", "b.s.", "beng", "b.com", "bcom", "b.ed", "llb", "ba ", "b.a", "degree"), 3),
    (("diploma", "higher diploma"), 2),
    (("high school", "secondary", "thanawiya"), 1),
)


# ---------------------------------------------------------------- months

def month_index(year: int, month: int) -> int:
    return year * 12 + (month - 1)


def _previous_month() -> dict:
    """The month before the reference month, as a month point."""
    index = month_index(*REFERENCE_MONTH) - 1
    return {"kind": "month", "year": index // 12, "month": index % 12 + 1}


def _parse_point(text: str):
    """'Mar 2020' -> (2020, 3); 'Summer 2021' -> season; '2020' -> year only."""
    text = text.strip().lower().replace(",", " ")
    season = next((s for s in SEASON_START if re.search(rf"\b{s}\b", text)), None)
    year = re.search(r"(19|20)\d{2}", text)
    if season and year:
        return {"kind": "season", "year": int(year.group(0)), "month": SEASON_START[season]}
    month = re.search(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)", text)
    if month and year:
        return {"kind": "month", "year": int(year.group(0)), "month": MONTH_NAMES[month.group(1)]}
    if year:
        return {"kind": "year", "year": int(year.group(0))}
    return None


def read_dates(dates: str):
    """Return (months, approximate, ambiguous) for one entry's date text, or (None, ...)."""
    if not isinstance(dates, str) or not dates.strip():
        return None, False, False
    text = dates.strip()
    if re.search(r"\b(?:part-time|contract|internship|intern)\b", text, re.I):
        text = re.sub(r"\([^)]*\)", " ", text)
    parts = re.split(r"\s+[-–]\s+", text, maxsplit=1)
    start = _parse_point(parts[0])
    if start is None:
        return None, False, False
    if len(parts) == 1:
        # A single period: a season is three months, a lone month is one month,
        # a lone year is not enough evidence to count anything.
        if start["kind"] == "season":
            return 3, True, False
        if start["kind"] == "month":
            return 1, False, True
        return None, False, False
    end_text = parts[1].strip().lower()
    if PRESENT_RE.search(end_text):
        # "Present" covers the last completed month: the current month is still
        # being worked, so it is not counted. Same convention the app documents.
        end = _previous_month()
    else:
        end = _parse_point(parts[1])
        if end is None:
            return None, False, False
    approximate = start["kind"] == "season" or end["kind"] == "season"
    ambiguous = start["kind"] == "year" or end["kind"] == "year"
    if start["kind"] == "year" and end["kind"] == "year":
        # Imprecise on both sides: count whole years between the two years.
        months = (end["year"] - start["year"]) * 12
        return (months if months > 0 else None), approximate, True
    if start["kind"] == "year":
        start = {"kind": "month", "year": start["year"], "month": 1}
    if end["kind"] == "year":
        end = {"kind": "month", "year": end["year"], "month": 12}
    months = month_index(end["year"], end["month"]) - month_index(start["year"], start["month"]) + 1
    return (months if months > 0 else None), approximate, ambiguous


def total_months(entries: list[dict]):
    """Union of the months covered by the entries. None when any entry is unreadable."""
    spans = []
    for e in entries:
        if e.get("months") is None:
            return None
        start_end = e.get("_span")
        if start_end:
            spans.append(start_end)
    if not spans:
        return None
    covered = set()
    for a, b in spans:
        covered.update(range(a, b + 1))
    return len(covered)


def span_of(dates: str):
    """Inclusive month indexes covered by one entry, for the overlap rule."""
    months, _, _ = read_dates(dates)
    if months is None:
        return None
    text = dates.strip()
    parts = re.split(r"\s+[-–]\s+", text, maxsplit=1)
    start = _parse_point(parts[0])
    if start is None:
        return None
    if len(parts) == 1:
        if start["kind"] == "season":
            a = month_index(start["year"], start["month"])
            return (a, a + 2)
        a = month_index(start["year"], start["month"])
        return (a, a)
    end_text = parts[1].strip().lower()
    if PRESENT_RE.search(end_text):
        end = _previous_month()
    else:
        end = _parse_point(parts[1])
        if end is None:
            return None
    if start["kind"] == "year" and end["kind"] == "year":
        a = month_index(start["year"], 1)
        return (a, a + (end["year"] - start["year"]) * 12 - 1)
    if start["kind"] == "year":
        start = {"kind": "month", "year": start["year"], "month": 1}
    if end["kind"] == "year":
        end = {"kind": "month", "year": end["year"], "month": 12}
    return (month_index(start["year"], start["month"]), month_index(end["year"], end["month"]))


# ---------------------------------------------------------------- new CVs

def cv(
    cv_id, title, summary, education, experience, skills,
    projects=(), certifications=(), soft_skills=(), layout="sections", notes="",
):
    return {
        "cv_id": cv_id, "title": title, "summary": summary,
        "education": education, "experience": experience, "skills": skills,
        "projects": list(projects), "certifications": list(certifications),
        "soft_skills": list(soft_skills), "layout": layout, "notes": notes,
    }


NEW_CVS = [
    cv(
        "C01", "Backend Engineer",
        "Backend engineer with six years building Python services for logistics and payments.",
        [{"degree": "B.Sc. in Computer Science", "institution": "Fictional Institute of Technology", "dates": "2019"}],
        [
            {"title": "Backend Engineer", "company": "Northwind Freight (fictional)", "dates": "Mar 2020 - Present",
             "bullets": []},
            {"title": "Junior Developer", "company": "Bluebird Pay (fictional)", "dates": "Jul 2019 - Feb 2020",
             "bullets": []},
        ],
        ["Python", "FastAPI", "Django", "REST APIs", "PostgreSQL", "Docker", "AWS", "Linux", "RabbitMQ"],
        layout="single_block",
        notes="The whole employment history is one paragraph, no per-job lines. Dates inside the paragraph.",
    ),
    cv(
        "C02", "UX Designer",
        "Designer with three years of product design work and two short internships.",
        [{"degree": "B.A. in Interaction Design", "institution": "Fictional College of Arts", "dates": "2021"}],
        [
            {"title": "UX Designer", "company": "Fictional Retail Co", "dates": "Sep 2023 - Present",
             "bullets": ["Ran usability tests and turned findings into wireframes and prototypes",
                         "Built and maintained the component library in Figma"]},
            {"title": "UX Intern", "company": "Fictional Bank", "dates": "Summer 2022",
             "bullets": ["Supported the design of an onboarding flow"]},
            {"title": "UI Design Intern", "company": "Fictional Studio", "dates": "Fall 2021",
             "bullets": ["Designed marketing pages in Figma"]},
        ],
        ["Figma", "Wireframes", "Prototyping", "Usability testing", "Design systems", "User research"],
        notes="Two of the three entries use season dates. Season months are an approximation.",
    ),
    cv(
        "C03", "Backend Developer",
        "Backend developer who wrote the employment dates loosely on the CV.",
        [{"degree": "B.Sc. in Information Systems", "institution": "Fictional University", "dates": "2020"}],
        [
            {"title": "Backend Developer", "company": "Fictional Logistics", "dates": "2020 - unknown",
             "bullets": ["Built Django services on PostgreSQL", "Deployed with Docker on Linux servers"]},
            {"title": "Python Developer", "company": "Fictional Retail", "dates": "knowledge of payments",
             "bullets": ["Wrote REST APIs and internal tooling"]},
        ],
        ["Python", "Django", "PostgreSQL", "REST APIs", "Docker", "Linux", "AWS"],
        notes="Date traps: 'unknown' and a description with no dates at all. The CV does not support an experience number.",
    ),
    cv(
        "C04", "Data Analyst",
        "Analyst with five years across retail and banking, including a part-time role.",
        [{"degree": "B.Sc. in Statistics", "institution": "Fictional State University", "dates": "2019"}],
        [
            {"title": "Data Analyst", "company": "Fictional Grocer", "dates": "Jan 2022 - Present (part-time)",
             "bullets": ["Built weekly sales dashboards in Power BI", "Wrote SQL against the warehouse"]},
            {"title": "Junior Analyst", "company": "Fictional Bank", "dates": "Jun 2019 - Dec 2021",
             "bullets": ["Prepared Excel reports and cleaned data in Python"]},
        ],
        ["SQL", "Excel", "Power BI", "Python", "pandas", "Dashboards"],
        notes="Part-time role: the dates carry no hours, so it counts like a full-time one.",
    ),
    cv(
        "C05", "Senior Backend Engineer",
        "Backend engineer running a full-time role and a consultancy at the same time.",
        [{"degree": "B.Sc. in Computer Engineering", "institution": "Fictional Polytechnic", "dates": "2019"}],
        [
            {"title": "Senior Backend Engineer", "company": "Fictional Startup", "dates": "Jan 2022 - Present",
             "bullets": ["Designed event-driven services with FastAPI and PostgreSQL",
                         "Ran the services on Docker and AWS"]},
            {"title": "Backend Consultant", "company": "Fictional Consultancy", "dates": "Jan 2022 - Dec 2024",
             "bullets": ["Advised two teams on distributed systems design"]},
        ],
        ["Python", "FastAPI", "PostgreSQL", "Docker", "AWS", "Kubernetes", "Distributed systems"],
        notes="Two jobs overlap completely in their start. The overlap is counted once.",
    ),
    cv(
        "C06", "Backend Developer",
        "Backend developer with four years of Django work, dates written as years only.",
        [{"degree": "B.Sc. in Computer Science", "institution": "Fictional Institute", "dates": "2020"}],
        [
            {"title": "Backend Developer", "company": "Fictional Media", "dates": "2020 - 2022",
             "bullets": ["Built Django services and PostgreSQL schemas"]},
            {"title": "Backend Developer", "company": "Fictional Shop", "dates": "2022 - 2024",
             "bullets": ["Maintained REST APIs and Docker images"]},
        ],
        ["Python", "Django", "PostgreSQL", "REST APIs", "Docker", "Linux"],
        notes="Year-only dates on both entries: imprecise, and the gold marks them ambiguous.",
    ),
    cv(
        "C07", "Data Analyst",
        "Analyst with one short contract and one longer role.",
        [{"degree": "B.Sc. in Economics", "institution": "Fictional University", "dates": "2023"}],
        [
            {"title": "Data Analyst (contract)", "company": "Fictional Agency", "dates": "Jan 2024 - Jan 2024",
             "bullets": ["Cleaned a campaign dataset and delivered one report"]},
            {"title": "Data Analyst", "company": "Fictional Retail", "dates": "Feb 2024 - Present",
             "bullets": ["Built dashboards in Power BI", "Wrote SQL and Python for recurring reporting"]},
        ],
        ["SQL", "Python", "Power BI", "Excel", "pandas"],
        notes="A one-month job must not count as zero months.",
    ),
    cv(
        "C08", "Computer Science Student",
        "Final-year CS student working on NLP and retrieval projects.",
        [{"degree": "B.Sc. in Computer Science", "institution": "Fictional University", "dates": "Expected 2027"}],
        [
            {"title": "Machine Learning Intern", "company": "Fictional AI Lab", "dates": "Jun 2026 - Sep 2026",
             "bullets": ["Fine-tuned a small language model on support tickets"]},
        ],
        ["Python", "PyTorch", "NLP", "LLMs", "RAG", "Transformers", "Git"],
        projects=[
            {"name": "RAG assistant for course notes", "bullets": ["Built retrieval over lecture notes with embeddings"]},
            {"name": "Arabic sentiment classifier", "bullets": ["Trained and evaluated a transformer classifier"]},
        ],
        notes="Degree still in progress: the gold marks education as partial for a role that asks for a degree.",
    ),
    cv(
        "C09", "Junior Frontend Developer",
        "Frontend developer with a diploma and two years of React work.",
        [{"degree": "Diploma in Web Development", "institution": "Fictional College", "dates": "2022"}],
        [
            {"title": "Frontend Developer", "company": "Fictional Studio", "dates": "Mar 2023 - Present",
             "bullets": ["Built responsive interfaces in React", "Turned Figma designs into components"]},
        ],
        ["HTML", "CSS", "JavaScript", "React", "Git", "Figma"],
        notes="Diploma against a role that asks for a bachelor's degree.",
    ),
    cv(
        "C10", "UX Designer",
        "Designer whose CV lists employers but no dates at all.",
        [{"degree": "B.A. in Graphic Design", "institution": "Fictional College of Arts", "dates": "2022"}],
        [
            {"title": "UX Designer", "company": "Fictional Health App", "dates": "",
             "bullets": ["Designed flows and prototypes in Figma", "Ran usability tests"]},
            {"title": "Junior Designer", "company": "Fictional Agency", "dates": "",
             "bullets": ["Produced wireframes and visual assets"]},
        ],
        ["Figma", "Wireframes", "Prototyping", "Usability testing"],
        notes="No dates anywhere: the CV does not support an experience number.",
    ),
    cv(
        "C11", "Marketing Manager moving into analytics",
        "Marketing manager with eight years in campaigns, now working in SQL and Tableau.",
        [{"degree": "B.A. in Business Administration", "institution": "Fictional University", "dates": "2017"}],
        [
            {"title": "Marketing Manager", "company": "Fictional Foods", "dates": "Mar 2018 - Present",
             "bullets": ["Owned the campaign budget and reported on channel performance",
                         "Built the team's first sales dashboard in SQL and Tableau"]},
        ],
        ["Excel", "SQL", "Tableau", "Python", "Stakeholder management"],
        projects=[
            {"name": "Sales dashboard", "bullets": ["SQL queries and a Tableau dashboard used by the sales team"]},
            {"name": "Churn analysis", "bullets": ["Explored churn drivers in Python and pandas"]},
        ],
        certifications=[{"name": "Google Data Analytics Certificate"}],
        notes="Career changer: long employment history, short analytics history.",
    ),
    cv(
        "C12", "Platform Engineer",
        "Platform engineer writing tool names the way the tools write them.",
        [{"degree": "B.Sc. in Computer Science", "institution": "Fictional Institute", "dates": "2020"}],
        [
            {"title": "Platform Engineer", "company": "Fictional Cloud Co", "dates": "Feb 2021 - Present",
             "bullets": ["Ran Kubernetes clusters and Terraform modules", "Kept CI pipelines green"]},
        ],
        ["NodeJS", "postgres", "CI-CD", "C++", "bash", "k8s", "terraform"],
        notes="Skill names in unusual casing and punctuation: NodeJS, postgres, CI-CD, k8s.",
    ),
    cv(
        "C13", "Staff Backend Engineer",
        "Senior engineer with ten years of backend work applying to a mid-level role.",
        [{"degree": "M.Sc. in Software Engineering", "institution": "Fictional University", "dates": "2015"}],
        [
            {"title": "Staff Backend Engineer", "company": "Fictional Payments", "dates": "Jan 2017 - Present",
             "bullets": ["Led the payments platform team", "Owned Django services on PostgreSQL and Redis"]},
        ],
        ["Python", "Django", "PostgreSQL", "Redis", "Docker", "AWS", "Kubernetes", "REST APIs", "Linux"],
        notes="Overqualified for the role: the gold expects a fit with a seniority warning.",
    ),
    cv(
        "C14", "Backend Developer",
        "Backend developer with no education section on the CV.",
        [],
        [
            {"title": "Backend Developer", "company": "Fictional Travel", "dates": "May 2019 - Present",
             "bullets": ["Built FastAPI services on PostgreSQL", "Ran services on Docker and AWS"]},
        ],
        ["Python", "FastAPI", "PostgreSQL", "Docker", "AWS", "Linux", "REST APIs", "Distributed systems"],
        notes="No education section at all.",
    ),
]


def single_block_paragraph(c: dict) -> str:
    first = c["experience"][0]
    parts = [f"{first['title']} at {first['company']} from {first['dates']}."]
    for e in c["experience"][1:]:
        parts.append(f"Before that, {e['title']} at {e['company']} from {e['dates']}.")
    parts.append(
        "I worked on Python services, FastAPI and Django REST APIs, PostgreSQL, Docker containers "
        "on AWS and Linux servers, and split a monolith into event-driven services with RabbitMQ."
    )
    return " ".join(parts)


def render_cv_text(c: dict) -> str:
    lines = [f"Candidate {c['cv_id']}", c["title"], "Email: candidate.{}@example.com".format(c["cv_id"].lower()), ""]
    lines += ["SUMMARY", c["summary"], ""]
    if c["education"]:
        lines.append("EDUCATION")
        for e in c["education"]:
            bits = [e["degree"], e["institution"], e["dates"]]
            lines.append(", ".join(b for b in bits if b))
        lines.append("")
    lines.append("EXPERIENCE")
    if c["layout"] == "single_block":
        lines.append(single_block_paragraph(c))
    else:
        for e in c["experience"]:
            head = f"{e['title']} - {e['company']}"
            if e["dates"]:
                head += f" ({e['dates']})"
            lines.append(head)
            for b in e["bullets"]:
                lines.append(f"- {b}")
    lines.append("")
    if c["projects"]:
        lines.append("PROJECTS")
        for p in c["projects"]:
            lines.append(p["name"])
            for b in p["bullets"]:
                lines.append(f"- {b}")
        lines.append("")
    lines.append("SKILLS")
    for s in c["skills"]:
        lines.append(f"- {s}")
    lines.append("")
    if c["certifications"]:
        lines.append("CERTIFICATIONS")
        for cert in c["certifications"]:
            lines.append(f"- {cert['name']}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


# ---------------------------------------------------------------- new jobs

def job(job_id, title, field, seniority, text, required, preferred, responsibilities,
        experience_requirements, education_requirements, required_years, has_headings=True, notes=""):
    return {
        "job_id": job_id, "job_title": title, "career_field": field, "seniority_level": seniority,
        "text": text.strip() + "\n", "required_skills": required, "preferred_skills": preferred,
        "responsibilities": responsibilities, "experience_requirements": experience_requirements,
        "education_requirements": education_requirements, "required_years": required_years,
        "has_headings": has_headings, "notes": notes,
    }


NEW_JOBS = [
    job(
        "J9", "Data Analyst", "Data and Analytics", "Mid level",
        """
Data Analyst

Summary of the posting, paraphrased. A retail company hires a data analyst.

Responsibilities:
- Build dashboards and reports for the commercial team
- Write SQL against the warehouse and clean the data
- Analyse campaign and sales performance and explain the findings
- Work with marketing and finance on recurring reporting

Requirements:
- SQL
- Excel
- Power BI or Tableau
- Python for data analysis
- 3+ years in an analyst role

Nice to have:
- dbt
- Experience with A/B testing
- A statistics or economics background

Education:
- Bachelor's degree in a quantitative field
""",
        ["SQL", "Excel", "Power BI or Tableau", "Python for data analysis"],
        ["dbt", "Experience with A/B testing", "A statistics or economics background"],
        ["Build dashboards and reports for the commercial team",
         "Write SQL against the warehouse and clean the data",
         "Analyse campaign and sales performance and explain the findings",
         "Work with marketing and finance on recurring reporting"],
        ["3+ years in an analyst role"],
        ["Bachelor's degree in a quantitative field"],
        3,
        notes="'Power BI or Tableau' is one requirement written as an alternative, and must stay one item.",
    ),
    job(
        "J10", "Platform Engineer", "Software Engineering", "Mid level",
        """
Platform Engineer

We are hiring a platform engineer for our fictional cloud team. You will run Kubernetes
clusters, write Terraform modules, keep CI pipelines green, and support developers on call.
You should know Linux, Docker, Kubernetes, Terraform, a cloud provider such as AWS, and a
scripting language such as Python or Bash. Nice to have: Go, Prometheus, and experience with
cost optimisation. This is a mid-level role and we expect around 3 years of hands-on
platform work.
""",
        ["Linux", "Docker", "Kubernetes", "Terraform", "AWS", "Python or Bash"],
        ["Go", "Prometheus", "Cost optimisation experience"],
        [],
        ["around 3 years of hands-on platform work"],
        [],
        3,
        has_headings=False,
        notes="No headings at all: the deterministic list reader finds nothing here by design.",
    ),
    job(
        "J11", "Marketing Manager", "Marketing", "Mid level",
        """
Marketing Manager

Responsibilities:
- Own the paid acquisition budget and report on return per channel
- Plan campaigns with the content and design teams
- Manage two marketing specialists and their priorities
- Review funnel data and propose experiments

Requirements:
- Google Ads or Meta Ads
- SEO
- Email marketing
- Analytics tools such as GA4
- 4+ years in digital marketing

Nice to have:
- Marketing automation
- Budget ownership above 100k

Experience: 4+ years
Education: Bachelor's degree preferred
""",
        ["Google Ads or Meta Ads", "SEO", "Email marketing", "Analytics tools such as GA4"],
        ["Marketing automation", "Budget ownership above 100k"],
        ["Own the paid acquisition budget and report on return per channel",
         "Plan campaigns with the content and design teams",
         "Manage two marketing specialists and their priorities",
         "Review funnel data and propose experiments"],
        ["4+ years in digital marketing"],
        ["Bachelor's degree preferred"],
        4,
        notes="Preferred skills sit under 'Nice to have', and education is a preference not a requirement.",
    ),
    job(
        "J12", "Junior Frontend Developer", "Software Engineering", "Junior",
        """
Junior Frontend Developer

Responsibilities:
- Build accessible interfaces in React
- Turn Figma designs into responsive components
- Fix bugs reported by the support team
- Write tests for the components you build

Requirements:
- HTML and CSS
- JavaScript
- React
- Git
- 1+ years of frontend work

Education:
- Bachelor's degree in computer science or a related field
""",
        ["HTML and CSS", "JavaScript", "React", "Git"],
        [],
        ["Build accessible interfaces in React",
         "Turn Figma designs into responsive components",
         "Fix bugs reported by the support team",
         "Write tests for the components you build"],
        ["1+ years of frontend work"],
        ["Bachelor's degree in computer science or a related field"],
        1,
        notes="Asks for a degree, so a diploma CV is below the requirement.",
    ),
    job(
        "J13", "Backend Developer", "Software Engineering", "Mid level",
        """
Backend Developer

Responsibilities:
- Build and maintain Django services
- Design database schemas and write migrations
- Review code and improve test coverage
- Work with the frontend team on API contracts

Requirements:
- Python
- Django
- PostgreSQL
- REST APIs
- Docker
- 2+ years of backend experience

Nice to have:
- Celery
- Redis

Education: Not specified
""",
        ["Python", "Django", "PostgreSQL", "REST APIs", "Docker"],
        ["Celery", "Redis"],
        ["Build and maintain Django services",
         "Design database schemas and write migrations",
         "Review code and improve test coverage",
         "Work with the frontend team on API contracts"],
        ["2+ years of backend experience"],
        [],
        2,
        notes="Mid-level role used for the overqualified-senior case and the year-only dates case.",
    ),
]


# ---------------------------------------------------------------- carried v1 items

def carried_v1_cv(cv_id: str) -> dict:
    """Read a v1 CV back into the same structure v2 uses, so its gold is frozen as a file."""
    import sys
    sys.path.insert(0, str(HERE.parent.parent))
    import gold as v1gold  # noqa: E402  (committed v1 method, unchanged)

    text = (V1 / "cvs" / f"{cv_id}.txt").read_text(encoding="utf-8")
    g = v1gold.cv_gold(text)
    # The bullets under each job line are the CV's own description of the role.
    descriptions: dict[str, list[str]] = {}
    current = None
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.isupper() and stripped:
            current = None
        elif stripped.startswith("- ") and current is not None:
            descriptions[current].append(stripped[2:].strip())
        elif re.match(r"^.+(?: - | at ).+ \((?:[A-Z][a-z]{2} )?(?:\d{4}|[A-Z][a-z]+).*\)$", stripped):
            current = stripped
            descriptions.setdefault(current, [])
    experience = []
    for item in g["experience"]:
        months, approximate, ambiguous = read_dates(item["dates"])
        key = f"{item['title']} - {item['company']} ({item['dates']})"
        experience.append({
            "title": item["title"], "company": item["company"], "dates": item["dates"],
            "description": descriptions.get(key, []),
            "months": months, "approximate": approximate, "ambiguous": ambiguous,
            "_span": span_of(item["dates"]),
        })
    return {
        "cv_id": cv_id, "title": text.splitlines()[1].strip(), "summary": "", "text": text,
        "education": [{"degree_line": e} for e in g["education"]],
        "experience": experience,
        "skills": g["skills"], "projects": [{"name": p["name"]} for p in g["projects"]],
        "certifications": [{"name": c["name"]} for c in g["certifications"]],
        "soft_skills": [], "layout": "sections", "notes": "Carried from dataset v1, unchanged.",
    }


def carried_v1_job(job_id: str) -> dict:
    import sys
    sys.path.insert(0, str(HERE.parent.parent))
    import gold as v1gold  # noqa: E402

    path = V1 / "jobs" / f"{job_id}.txt"
    text = path.read_text(encoding="utf-8")
    g = v1gold.job_gold(v1gold.job_text(path))
    exp_reqs, edu_reqs = [], []
    for line in text.splitlines():
        low = line.strip().lower()
        if low.startswith("experience:"):
            exp_reqs.append(line.split(":", 1)[1].strip())
        elif low.startswith("education:"):
            value = line.split(":", 1)[1].strip()
            if value and value.lower() not in ("not specified", "none"):
                edu_reqs.append(value)
    years = 0
    for req in exp_reqs:
        found = re.search(r"(\d+)\s*\+?", req)
        if found:
            years = max(years, int(found.group(1)))
    return {
        "job_id": job_id, "job_title": text.splitlines()[0].strip(), "career_field": "",
        "seniority_level": "", "text": v1gold.job_text(path),
        "required_skills": g["required_skills"], "preferred_skills": [],
        "responsibilities": g["responsibilities"],
        "experience_requirements": exp_reqs, "education_requirements": edu_reqs,
        "required_years": years, "has_headings": True,
        "notes": "Carried from dataset v1, unchanged.",
    }


# ---------------------------------------------------------------- cases

NEW_CASES = [
    ("C01", "J1", "suitable", "backend", "senior", "Single text block: the dates inside the paragraph still count."),
    ("C02", "J2", "partial", "uiux", "mid", "Season dates: two of three entries are seasons, so the total is approximate."),
    ("C03", "J1", "partial", "backend", "senior", "Date traps: 'unknown' and a dateless line. Strong skills, unreadable dates."),
    ("C04", "J9", "suitable", "data", "mid", "Part-time role counts like a full-time one."),
    ("C05", "J1", "partial", "backend", "senior", "Two jobs overlap from the same month; the overlap counts once."),
    ("C06", "J13", "suitable", "backend", "mid", "Year-only dates, four years of Django work."),
    ("C07", "J9", "partial", "data", "mid", "One-month contract counts as one month, not zero; the total is 35 months, just under the three years asked for."),
    ("C08", "J5", "suitable", "ai", "student", "Degree in progress, strong AI projects."),
    ("C09", "J12", "partial", "frontend", "junior", "Diploma against a bachelor's requirement."),
    ("C10", "J2", "partial", "uiux", "mid", "No dates on the CV, so experience cannot be established."),
    ("C11", "J9", "partial", "data", "mid", "Career changer: eight years of work, one year of analytics."),
    ("C12", "J10", "partial", "devops", "mid", "Unusual skill spelling, and the job text has no headings."),
    ("C13", "J13", "suitable", "backend", "senior", "Overqualified senior against a mid-level role."),
    ("C14", "J1", "suitable", "backend", "senior", "No education section; the job asks for none."),
    ("F07", "J11", "not_suitable", "design", "mid", "UI/UX designer against a marketing manager role."),
    ("F14", "J9", "partial", "data", "junior", "Junior data scientist: the skills fit, the years do not reach the three asked for."),
    ("F21", "J11", "partial", "marketing", "mid", "Digital marketer with three years against a role asking for four."),
    ("F22", "J11", "partial", "marketing", "mid", "Social media specialist: no paid ads and no SEO."),
    ("F19", "J12", "partial", "frontend", "junior", "Frontend student with projects but no dated frontend work against a role asking for a year."),
    ("F15", "J9", "partial", "data", "mid", "Data analyst with SQL and BI, but short of the three years asked for."),
    ("F17", "J9", "not_suitable", "finance", "senior", "Accountant against a data analyst role."),
    ("F23", "J11", "not_suitable", "sales", "mid", "Sales representative against a marketing manager role."),
]


# ---------------------------------------------------------------- expected answers

def degree_level_from_text(text: str) -> int:
    low = (text or "").lower()
    for words, level in DEGREE_LEVEL:
        if any(w in low for w in words):
            return level
    return 0


def required_degree_level(education_requirements: list[str]) -> int:
    levels = [degree_level_from_text(r) for r in education_requirements or []]
    return max(levels) if levels else 0


FIELD_WORDS = {
    "quantitative": ("statistics", "statistical", "mathematics", "math", "economics", "physics",
                     "computer science", "engineering", "data"),
    "computer science": ("computer science", "software", "information systems",
                         "computer engineering", "informatics", "engineering"),
}


def _education_texts(entries: list) -> list[str]:
    texts = []
    for e in entries:
        if isinstance(e, dict):
            texts.append(" ".join(str(e.get(k, "")) for k in ("degree", "degree_line", "institution")))
        else:
            texts.append(str(e))
    return [t for t in texts if t.strip()]


def expected_education_answer(cv_gold: dict, job_gold: dict) -> str:
    """meets / partial / below / unknown / not_required, by the rules in the module docstring."""
    requirements = job_gold.get("education_requirements") or []
    required = required_degree_level(requirements)
    entries = cv_gold.get("education") or []
    if not entries:
        return "unknown" if required else "not_required"
    if not required:
        return "not_required"
    texts = _education_texts(entries)
    joined = " ".join(texts).lower()
    level = max((degree_level_from_text(t) for t in texts), default=0)
    progress_words = re.compile(r"\b(?:expected|in progress|in-progress|pursuing|studying|student)\b", re.I)
    in_progress = any(
        progress_words.search(" ".join(str(e.get(k, "")) for k in ("dates", "degree", "degree_line")))
        for e in entries if isinstance(e, dict)
    )
    if level < required:
        return "below"
    # A degree in the right field, or a requirement that names no field.
    named = next((field for field in FIELD_WORDS if any(field in r.lower() for r in requirements)), None)
    if named and not any(word in joined for word in FIELD_WORDS[named]):
        return "partial"
    if in_progress:
        return "partial"
    return "meets"


def expected_experience_answer(cv_gold: dict, job_gold: dict) -> str:
    months = cv_gold.get("total_months")
    years = job_gold.get("required_years") or 0
    if not years:
        return "not_required"
    if months is None:
        return "unreadable"
    return "meets" if months >= years * 12 else "short"


# ---------------------------------------------------------------- skill equivalents

EQUIVALENTS = [
    ("NodeJS", "Node.js"), ("Node.js", "NodeJS"), ("postgres", "PostgreSQL"),
    ("PostgreSQL", "postgres"), ("k8s", "Kubernetes"), ("Kubernetes", "k8s"),
    ("JS", "JavaScript"), ("JavaScript", "JS"), ("React.js", "React"),
    ("ML", "Machine learning"), ("Machine learning", "ML"), ("AWS", "Amazon Web Services"),
    ("CI-CD", "CI/CD"), ("scikit-learn", "Scikit-learn"), ("REST APIs", "REST API"),
]


def _key(text: str) -> str:
    low = str(text or "").lower().replace("&", " and ")
    low = re.sub(r"[^a-z0-9+#]+", " ", low)
    return " ".join(low.split())


def same_skill(a: str, b: str) -> bool:
    if _key(a) == _key(b):
        return True
    pairs = {(_key(x), _key(y)) for x, y in EQUIVALENTS}
    if (_key(a), _key(b)) in pairs:
        return True
    # "Power BI or Tableau" is satisfied by either side of the alternative.
    for side in re.split(r"\s+or\s+", b):
        if _key(side) and _key(side) == _key(a):
            return True
    return False


def skill_match_labels(cv_gold: dict, job_gold: dict) -> list[dict]:
    rows = []
    skills = cv_gold.get("skills") or []
    for req in job_gold.get("required_skills") or []:
        hit = next((s for s in skills if same_skill(s, req)), None)
        rows.append({
            "cv_id": cv_gold["cv_id"], "job_id": job_gold["job_id"], "requirement": req,
            "expected": "matched" if hit else "missing", "matched_with": hit or "",
        })
    return rows


# ---------------------------------------------------------------- write

def main() -> None:
    (HERE / "cvs").mkdir(parents=True, exist_ok=True)
    (HERE / "jobs").mkdir(parents=True, exist_ok=True)
    (HERE / "gold").mkdir(parents=True, exist_ok=True)

    cvs: dict[str, dict] = {}
    for c in NEW_CVS:
        text = render_cv_text(c)
        (HERE / "cvs" / f"{c['cv_id']}.txt").write_text(text, encoding="utf-8")
        block = single_block_paragraph(c) if c["layout"] == "single_block" else ""
        experience = []
        for e in c["experience"]:
            months, approximate, ambiguous = read_dates(e["dates"]) if e["dates"] else (None, False, False)
            experience.append({
                "title": e["title"], "company": e["company"], "dates": e["dates"],
                "description": e.get("bullets") or ([block] if block else []),
                "months": months, "approximate": approximate, "ambiguous": ambiguous,
                "_span": span_of(e["dates"]) if e["dates"] else None,
            })
        gold = {
            "cv_id": c["cv_id"], "language": "en", "file": f"cvs/{c['cv_id']}.txt",
            "skills": c["skills"], "soft_skills": c["soft_skills"],
            "education": c["education"], "experience": experience,
            "projects": c["projects"], "certifications": c["certifications"],
            "notes": c["notes"],
        }
        gold["total_months"] = total_months(experience)
        cvs[c["cv_id"]] = gold

    v1_case_cvs = sorted({
        row["cv_id"] for row in csv.DictReader((V1 / "cases.csv").open(encoding="utf-8"))
        if row["language"] == "en"
    })
    for cv_id in v1_case_cvs:
        source = carried_v1_cv(cv_id)
        (HERE / "cvs" / f"{cv_id}.txt").write_text(source.pop("text"), encoding="utf-8")
        source["file"] = f"cvs/{cv_id}.txt"
        source["total_months"] = total_months(source["experience"])
        cvs[cv_id] = source

    jobs: dict[str, dict] = {}
    for j in NEW_JOBS:
        (HERE / "jobs" / f"{j['job_id']}.txt").write_text(j["text"], encoding="utf-8")
        gold = {k: v for k, v in j.items() if k != "text"}
        gold["file"] = f"jobs/{j['job_id']}.txt"
        jobs[j["job_id"]] = gold

    v1_case_jobs = sorted({
        row["job_id"] for row in csv.DictReader((V1 / "cases.csv").open(encoding="utf-8"))
        if row["language"] == "en"
    })
    for job_id in v1_case_jobs:
        source = carried_v1_job(job_id)
        (HERE / "jobs" / f"{job_id}.txt").write_text(source.pop("text"), encoding="utf-8")
        source["file"] = f"jobs/{job_id}.txt"
        jobs[job_id] = source

    cases = []
    for row in csv.DictReader((V1 / "cases.csv").open(encoding="utf-8")):
        if row["language"] != "en":
            continue
        cases.append({
            "case_id": row["cv_id"] + "-" + row["job_id"], "cv_id": row["cv_id"], "job_id": row["job_id"],
            "expected_verdict": row["expected"], "field": row["field"], "level": row["level"],
            "language": "en", "note": row["note"], "source": "v1",
        })
    for cv_id, job_id, verdict, field, level, note in NEW_CASES:
        cases.append({
            "case_id": f"{cv_id}-{job_id}", "cv_id": cv_id, "job_id": job_id,
            "expected_verdict": verdict, "field": field, "level": level,
            "language": "en", "note": note, "source": "v2",
        })

    for case in cases:
        case["expected_education_answer"] = expected_education_answer(cvs[case["cv_id"]], jobs[case["job_id"]])
        case["expected_experience_answer"] = expected_experience_answer(cvs[case["cv_id"]], jobs[case["job_id"]])

    fields = ["case_id", "cv_id", "job_id", "expected_verdict", "field", "level", "language",
              "expected_education_answer", "expected_experience_answer", "source", "note"]
    with (HERE / "cases.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(cases)

    for cv_id, gold in cvs.items():
        clean = {k: v for k, v in gold.items() if k != "experience"}
        clean["experience"] = [{k: v for k, v in e.items() if k != "_span"} for e in gold["experience"]]
        (HERE / "gold" / f"cv_{cv_id}.json").write_text(
            json.dumps(clean, ensure_ascii=False, indent=1), encoding="utf-8")
    for job_id, gold in jobs.items():
        (HERE / "gold" / f"job_{job_id}.json").write_text(
            json.dumps(gold, ensure_ascii=False, indent=1), encoding="utf-8")

    with (HERE / "skills_equivalents.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["name_a", "name_b"])
        writer.writerows(EQUIVALENTS)

    labels = []
    for case in cases:
        labels.extend(skill_match_labels(cvs[case["cv_id"]], jobs[case["job_id"]]))
    with (HERE / "gold" / "skill_match_labels.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["cv_id", "job_id", "requirement", "expected", "matched_with"])
        writer.writeheader()
        writer.writerows(labels)

    print(f"CVs: {len(cvs)}  jobs: {len(jobs)}  cases: {len(cases)}")
    print("verdicts:", {v: sum(1 for c in cases if c['expected_verdict'] == v) for v in ("suitable", "partial", "not_suitable")})
    print("hard cases:", sum(1 for c in cases if c["source"] == "v2"))
    print("skill labels:", len(labels), {e: sum(1 for l in labels if l['expected'] == e) for e in ("matched", "missing")})


if __name__ == "__main__":
    main()
