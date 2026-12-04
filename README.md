# CareerLens

CareerLens reads a CV and a job description, scores how well the candidate fits
the job, explains every required skill that was matched or missed, and points to
official documentation for each gap. It runs as an Arabic web app (Streamlit) and
as an HTTP API (FastAPI) that a backend can call.

The interface is in Arabic. The code, the tests and this file are in English,
with an Arabic summary at the end.

## Project summary

**Problem.** A candidate or recruiter wants to know how well a CV fits a job and
what is missing.

**Approach.** Language models read the CV and the job text into structured data.
A rule-based engine, with a small local sentence-similarity model, turns that
data into a score out of 100 with a reason for every required skill. Missing
skills get a priority and links to official documentation.

**Result on a small test.** On 24 fictional English CV and job pairs the system
gave the expected verdict in 17 (71%), was never more than one step away, and
never called a non-fit suitable. It is stricter than the expected verdicts on
near matches. See `evaluation/reports/baseline-v0.md`.

**Limits.** Small, fictional, English-only evaluation with a single run, so it
shows direction and not real-world accuracy. Provider output varies by a few
points between runs. Three known scoring issues are documented and not fixed
yet (`docs/architecture.md`). The web app is a demo with one shared password.

**More documents.** `docs/architecture.md` (pipeline, models, deployment),
`docs/api.md` (HTTP API), `docs/demo-script.md` (presentation steps and what to
avoid), `docs/viva-questions.md` (likely questions with answers) and
`docs/career-classifier-review.md`.

## What it does

1. **Reads the CV.** PDF (including hyperlinks embedded in the file), DOCX
   (paragraphs and tables) and TXT. The text is cleaned, split into sections, and
   searched for contact details (email, phone, LinkedIn, GitHub, portfolio).
2. **Extracts the CV as structured data.** A language model returns name, summary,
   education, experience, projects, skills, soft skills, languages and
   certificates as JSON. The answer is validated against a schema, sent back once
   with the validation error if it is wrong, and retried on the second provider if
   the first fails. A text check afterwards adds skills and certificates the model
   missed, and lists what it added.
3. **Reads the job description.** The requirement, responsibility, nice-to-have,
   years and education lists are read from the lines under the matching headings,
   so the same text always gives the same lists. The model supplies the job title,
   field and seniority, and fills the lists only when the text has no headings.
4. **Scores the fit.** Four weighted axes with a reason for every required skill,
   a seniority gap warning, and an explanation of what the score is based on
   (see below).
5. **Suggests what to learn next.** One official documentation link per missing
   skill, with a short Arabic note on why it matters. The API also returns a
   priority for each gap and an ordered learning roadmap.
6. **Asks the candidate to confirm the specialty**, and keeps the confirmed value
   with the analysis.

## Install

Python 3.10 or newer.

```bash
pip install -r requirements.txt
```

On a machine without a GPU, install the smaller CPU build of PyTorch first:

```bash
pip install -r requirements-cpu.txt
pip install -r requirements.txt
```

The first analysis downloads the sentence-embedding model
(`sentence-transformers/all-MiniLM-L6-v2`, about 90 MB). Run one analysis before
a demo so the download is not part of it.

## Configure

Provider keys go in environment variables, never in the code:

```bash
cp .env.example .env        # then fill GEMINI_API_KEY and GROQ_API_KEY
```

The web app asks for a password before it shows anything. It reads that password
from Streamlit secrets, not from `.env`:

```bash
cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # then set APP_PASSWORD
```

## Run the web app

```bash
streamlit run app.py
```

## Run the tests

```bash
pip install -r requirements-api.txt   # includes the API extras the tests import
pytest
```

The tests do not call a provider and run offline in about ten seconds. They cover the scoring contract, the job
description contract, skill matching, the degree levels, the rate-limit waits and
every API error path.

## Run the HTTP API

```bash
pip install -r requirements-api.txt
export GROQ_API_KEY=...  GEMINI_API_KEY=...
export API_KEY=choose-a-secret        # optional: require X-API-Key on /v1/analyze
uvicorn api:app --host 0.0.0.0 --port 8000
```

`GET /health` reports whether the provider keys are set. `POST /v1/analyze` takes
`cv_file` plus `job_text` or `job_file` and returns the score, the four sub-scores,
each required skill with a reason, the learning resources and the extracted
candidate data.

`docs/api.md` has the full request, a real response, the error table and notes for
a backend and a frontend, in English and Arabic.

## How the score is computed

The overall score is out of 100 and adds four axes (`WEIGHTS` in
`matching_engine.py`):

| Axis | Weight | What it measures |
| --- | --- | --- |
| Skills | 45 | Required skills found in the CV, plus up to 10 bonus points for the nice-to-haves |
| Responsibilities | 25 | How close each job responsibility is to the closest line of the CV's experience or projects |
| Experience | 20 | Years of experience taken from the job dates, compared with the years the job asks for |
| Education | 10 | Degree level (60%) and how close the field is (40%) |

**Skills.** Each requirement is matched by name, alias, an implied tool
(PostgreSQL covers SQL), containment, an alternative in the requirement
("FastAPI or Django"), a compound requirement ("Figma: auto layout, variants"),
a portfolio link for a portfolio requirement, or sentence similarity. A
requirement that is only partly there counts as a half and is listed as "needs a
human look". The axis score is `(matched + 0.5 x review) / required x 100`, plus
`matched nice-to-haves / nice-to-haves x 10`.

**Responsibilities.** Every bullet of the CV's experience and projects is compared
with every responsibility, and each responsibility keeps its best match. The axis
score is the average of those best matches. When the job asks for three years or
more and the CV has projects but no jobs, the axis is multiplied by 0.65.

**Experience.** `min(candidate years / required years, 1) x 100`. The years come
from the dates on the CV, in whole months, and the month a job ends counts
("Jan 2022 - Dec 2023" is 24 months). An open range ("Present", "Current") runs to
the current month. Overlapping jobs are merged so parallel work is not counted
twice. When the CV has usable dates they decide the number; the extractor's own
`total_experience_years` is used only when no usable dates can be read, and the
result says which source was used and whether it is uncertain. No minimum in the
job means 100.

**Education.** Degree level is 100 when the CV meets the level the job asks for, 75
when it is one level below, 50 otherwise. That part is 60% of the axis; the other
40% is how close the field is. Degrees written as `B.Sc.`, `B.S.`, `MBA`, `Ph.D.`
or in Arabic are read.

**The relevance rule.** Experience and education are the two axes that a CV from
another field can collect without matching anything, so they count in proportion
to how relevant the CV is. Relevance is the weighted average of the skills and
responsibilities scores, over the axes the job actually gave requirements for. At
50 or above, both axes count fully. Below 50 they are multiplied by
`(relevance / 50)²`. Weights, thresholds and statuses do not change.

That is why the overall score can be lower than the four sub-scores added with
their weights, and the app and the API both show the multiplier
(`score.relevance.gate`).

A worked example, with made-up numbers:

| Axis | Score | Weight |
| --- | --- | --- |
| Skills | 80 | 45 |
| Responsibilities | 50 | 25 |
| Experience | 100 | 20 |
| Education | 100 | 10 |

Relevance is `(80 x 45 + 50 x 25) / 70 = 69.3`, so the multiplier is 1 and the
total is `(80 x 45 + 50 x 25 + 100 x 20 + 100 x 10) / 100 = 78.5`.

If the same CV scores 20 on skills and 20 on responsibilities, relevance is 20,
the multiplier is `(20 / 50)² = 0.16`, and the total becomes
`(20 x 45 + 20 x 25 + (100 x 20 + 100 x 10) x 0.16) / 100 = 18.8`.

**Status.** A seniority gap (the job asks for three years or more and the CV has
less than half of it) blocks acceptance whatever the score.

| Overall score | Status |
| --- | --- |
| 85 and above | Accepted for Interview |
| 60 to 84.99 | Potentially Suitable |
| 40 to 59.99 | Needs Review |
| Below 40 | Rejected |
| Any score, with a seniority gap | Not Accepted (Seniority / Skill Gap) |

`evaluation_coverage` reports the share of the weights that had requirements in
the job description, so a job with no education line is visibly scored on less.

## Evaluation

The `evaluation/` folder measures the system on a small **fictional** dataset (no real CVs). Details are in `evaluation/datasets/v1/`.

```bash
# live run (calls the LLM providers, so it uses the API quota); save the extractions for later replays
python evaluation/run_evaluation.py --save-extractions --label my-run
# replay the matching offline from saved extractions (no LLM calls)
python evaluation/run_evaluation.py --mode replay --extractions evaluation/extractions --label replay
# only compute metrics from an existing results file, compare with an earlier run
python evaluation/run_evaluation.py --mode metrics --run results.json --before evaluation/reports/baseline-v0.json
# repeat the same cases to measure stability
python evaluation/run_evaluation.py --repeat 3
# compare embedding models on labeled skill and responsibility pairs
python evaluation/embedding_comparison.py
```

What it reports: extraction precision/recall/F1 against gold answers, verdict accuracy and macro F1, false accepts, how far wrong cases are, score separation (AUC), ranking agreement, stability across repeats, and a before/after comparison that lists improvements and regressions.

Baseline on 24 English fictional pairs: 17 of 24 correct (71%), macro F1 0.72, no false accepts, never more than one step off. The 7 wrong cases are all too strict (a fit called weaker than expected), 6 of them "partial" fits called not suitable. The expected verdicts were fixed before the run and the scoring was not tuned to them. The set is small, fictional, English-only and was run once, so it shows direction, not real-world accuracy.

Embedding models (`evaluation/reports/embedding_comparison.md`): no tested model is clearly better than the current all-MiniLM-L6-v2 on both skills and responsibilities, so it stays. Thresholds are not changed from this small set.

## Project layout

| File | What it holds |
| --- | --- |
| `app.py` | Streamlit page, password gate, the pipeline and the results screen |
| `ui.py` | HTML and CSS for the results, all values escaped |
| `main.py` | `analyze_cv`: extraction, cleaning, sections, contacts, model extraction, backfill |
| `cv_extractor.py` | PDF, DOCX and TXT text extraction |
| `cv_cleaner.py`, `cv_section_parser.py`, `contact_extractor.py` | Text cleaning, section splitting, contact details |
| `skill_extractor.py` | Skill dictionary and spaCy phrase matching |
| `ai_resume_extractor.py` | Schema, prompt, provider calls, validation, repair, retries |
| `extraction_backfill.py` | Adds what the model missed, and records what it added |
| `job_description_analyzer.py`, `jd_structure.py` | Job description analysis and the lists read from the text |
| `matching_engine.py` | Scoring, skill explanations, degree levels, relevance |
| `learning_advisor.py` | Learning resources, restricted to a list of official domains |
| `skill_roadmap.py` | Gap priorities and the ordered learning roadmap (no LLM) |
| `security.py` | Upload checks, size caps, rate limit, log redaction, file cleanup |
| `monitoring.py` | Optional in-memory counters for provider calls, failures and timing |
| `evaluation/` | Fictional dataset, metrics, replay, stability and embedding comparison |
| `docs/` | Architecture, API, demo script, likely questions, classifier review |
| `parallel.py` | Runs the CV and the job analysis at the same time |
| `api.py` | FastAPI service |
| `career_classifier.py` | Optional LLM specialty classifier, not used by the app and not evaluated (see `docs/career-classifier-review.md`) |
| `tests/` | pytest suite and fixtures |
| `scripts/` | Manual checks that call a real provider |

## Data and privacy

- Provider keys and the app password are read from the environment and from
  `.streamlit/secrets.toml`. Neither is in the repository.
- Each analysis is written to `outputs/<id>_analysis.json`. That file holds the CV
  text, the contact details and the result, so treat it as personal data. The
  folder is git-ignored. Files older than `OUTPUT_RETENTION_DAYS` (default 7) are
  deleted when the app starts and after each analysis; set it to `0` to turn the
  cleanup off. Tell anyone who uploads a CV that it is sent to an outside AI provider
  for extraction and kept in `outputs/` for the retention period.
- Uploads are checked by their real content, not only the extension: a renamed
  file, a damaged or password protected file, a file over `API_MAX_UPLOAD_MB`
  (10) and a PDF over 15 pages are refused with a clear message. The text sent
  to the models is capped (`API_MAX_TEXT_CHARS`, default 60000).
- Logs never carry CV text. File names are logged as a short hash, and emails,
  phone numbers and keys are removed from log lines and error traces.
- The API needs `API_KEY` when `APP_ENV=production` (it refuses requests without
  one) and limits each key to `API_RATE_LIMIT_PER_MINUTE` calls (default 30). See
  `docs/api.md`.
- The HTTP API keeps nothing on disk. Uploaded files are deleted after the request.
- No CV, and no example taken from a real person, is in this repository.

## Experiment tracking and monitoring (optional, free)

- **MLflow** (offline experiments): `python evaluation/run_evaluation.py --mlflow ...`
  logs provider models, prompt versions, weights, thresholds, git commit and all
  metrics to a local `mlflow.db`. View with
  `mlflow ui --backend-store-uri sqlite:///mlflow.db`. MLflow is not in
  `requirements.txt`; the live app never imports it. Install it with
  `pip install mlflow` only where you want the table.
- **Monitoring** (live app): `monitoring.py` counts provider calls, failures,
  fallback use, tokens, response time and extraction failures in memory. The API
  shows them at `GET /v1/metrics` (same `X-API-Key` as `/v1/analyze`). Set
  `MONITORING_FILE=metrics.jsonl` to keep a history. No CV or job text, names
  or file names are stored. `fallback_used` means the job analysis was not
  answered by the first provider (Groq).

## Architecture

The full diagram, the model table and the deployment review are in
`docs/architecture.md`. In short:

```
CV + job text -> document extraction -> cleaning -> CV extraction (LLM)
                                     -> job analysis (headings + LLM)
-> skill / responsibility matching -> experience / education matching
-> final score -> skill gap priorities -> learning roadmap -> results
```

Models: CV extraction tries Gemini `gemini-flash-latest` first and Groq
`openai/gpt-oss-20b` second; job analysis tries Groq first and Gemini second.
Similarity uses a local `all-MiniLM-L6-v2`. Scoring, gap
priorities and the roadmap use no LLM.

## Deployment

- Web app: `streamlit run app.py` (set `APP_PASSWORD` in Streamlit secrets).
- API: `APP_ENV=production API_KEY=... uvicorn api:app --host 0.0.0.0 --port 8000`.
- `GET /health` checks the process and that provider keys are set. It does not
  call a provider.
- Run one analysis before a demo so the embedding model is downloaded.
- Review of each area: `docs/architecture.md`.

## Limits worth knowing

- One analysis makes two provider calls and takes about 10 to 60 seconds. Free
  provider tiers are rate limited per minute and per day, and the app waits for a
  short reset before retrying.
- Providers do not promise identical output even at temperature 0, so the same CV
  and job can move by a few points between runs.
- If the embedding model cannot be downloaded, matching falls back to word overlap
  and the scores are not comparable with the normal ones.
- The web app is protected by one shared password and keeps state in the browser
  session. It is built for a demo, not for many users at once.
- Experience is counted from the dates on the CV, in whole months. A season such as
  "Summer 2021" is counted as its three calendar months, which is an approximation.
  A part-time job counts the same as a full-time one, because the dates carry no
  hours. Dates written in Arabic, Arabic-Indic digits, and experience requirements
  written in Arabic are not parsed yet; that is the next planned enhancement, and
  English CVs and job descriptions are the supported scope for now.

## بالعربي

CareerLens بيقرا السيرة الذاتية (PDF أو DOCX أو TXT) وتوصيف الوظيفة، ويطلع نسبة
تقارب من 100 على أربع محاور: المهارات 45%، المسؤوليات 25%، سنوات الخبرة 20%،
والتعليم 10%. كل مهارة مطلوبة بيظهر سبب مطابقتها أو نقصها، وفيه تحذير لو الوظيفة
بتطلب خبرة أكبر من اللي في السيرة، ومصدر رسمي واحد لكل مهارة ناقصة.

درجة الخبرة والتعليم بتتحسب بنسبة من وزنها حسب ملاءمة السيرة للوظيفة: لو الملاءمة
50% أو أكتر بيتحسبوا كامل، ولو أقل بيتضربوا في (الملاءمة ÷ 50)². عشان كده النسبة
النهائية ممكن تكون أقل من مجموع الدرجات الأربع بأوزانها.

للتشغيل: `pip install -r requirements.txt`، وبعدها حطي المفاتيح في `.env` وكلمة
السر في `.streamlit/secrets.toml` (فيه ملف مثال لكل واحد فيهم)، وبعدها
`streamlit run app.py`. للاختبارات: `pip install -r requirements-api.txt` وبعدها
`pytest`. للـ API: `uvicorn api:app --port 8000` والتفاصيل في `docs/api.md`.

كل تحليل بيتحفظ في `outputs/` كملف JSON فيه نص السيرة وبيانات التواصل، فالملف ده
بيانات شخصية، وهو مش مرفوع على الريبو. الملفات الأقدم من 7 أيام بتتمسح تلقائيًا (`OUTPUT_RETENTION_DAYS`).
