# Evaluation dataset v2

English only, fictional only. No real CVs, no personal data, no API keys.

- 46 cases: the 24 English cases of v1, carried unchanged, plus 22 new cases
- 38 CVs, 12 job texts
- 22 of the 46 cases are deliberately hard (dates written loosely, seasons, a
  single employment paragraph, no dates, an overlap, a part-time role, a
  one-month contract, a diploma against a degree requirement, a degree still in
  progress, a career changer, an overqualified senior, unusual skill spelling,
  a job text with no headings)

Dataset v1 is untouched. `evaluation/datasets/v1` and its report
`evaluation/reports/baseline-v0.md` (17/24 = 71%) stay exactly as they were, so
the baseline can always be reproduced.

## Layout

```
build_v2.py            writes every file below from one structured source
cases.csv              one row per case: expected verdict, expected education
                       answer, expected experience answer, field, level, note
cvs/                   the CV texts (F.. carried from v1, C.. new)
jobs/                  the job texts (J.. carried from v1, J9..J13 new)
gold/cv_<id>.json      gold answer for one CV
gold/job_<id>.json     gold answer for one job text
gold/skill_match_labels.csv   per case: requirement, expected matched/missing
skills_equivalents.csv hand-written table of names the dataset itself uses
review_sample.md       ten expected answers, for independent review
```

The gold answers are separate files. Nothing in the scoring code writes to them,
and they must never be edited to fit a prediction. If a gold answer turns out to
be wrong, it is changed in a commit that says so, before the next run.

## Where the gold answers come from

The CV and job texts are written from the same structured data that writes the
gold files (`build_v2.py`), so a gold answer cannot drift from the text it
describes. The 24 carried v1 items are read back with the committed v1 method
(`evaluation/gold.py`) and frozen into v2 gold files.

## Labeling rules

- Months are counted inclusive: "Jan 2022 - Dec 2023" is 24 months.
- "Present" / "Current" ends at the last completed month before the reference
  month (2026-12, so 2026-11). The current month is still being worked, so it is
  not counted.
- A season is its three calendar months (Summer 2021 = Jun-Aug 2021). This is an
  approximation and the entry is marked `approximate`.
- A year-only range counts from January of the first year to December of the
  year before the last one: "2020 - 2022" is 24 months. Those entries are marked
  `ambiguous`.
- Overlapping jobs are counted once: the CV total is the union of the months.
- An entry whose dates cannot be read gets `months: null` and makes the CV total
  null, because the CV does not support a single number.
- Education level: school 1, diploma 2, bachelor 3, master 4, phd 5. The expected
  answer for a case is `meets`, `partial`, `below`, `unknown` or `not_required`.
  A degree still in progress is `partial` when it would meet the requirement once
  finished. When the job names a field (quantitative, computer science) and the
  degree is in another field, the answer is `partial`: the level is met, the
  field is not.
- Expected experience answer: `unreadable` when the CV total is null, `meets`
  when the months reach the years the job asks for, `short` when they do not,
  `not_required` when the job asks for no years.
- Skill-match labels are derived from the gold skills and the gold required
  skills using `skills_equivalents.csv`. They describe the pair of lists, not any
  particular matcher.
- Expected verdicts were fixed from the CV and job facts before any scoring run,
  with the reason written in the `note` column. They were not adjusted after
  seeing a score.

## Reviewer notes (agreed 4 December 2026)

The ten expected answers in `review_sample.md` were reviewed and accepted as the expected answers for
the next run, with three notes. They are recorded here so the rules stay explicit and fixed:

1. **The experience rules are approximations, and they must stay explicit and fixed.** The full list is
   in "Labeling rules" above: inclusive months, Present ending at the last completed month before the
   fixed reference month, a season as its three calendar months, a year-only range as the years between
   the two years, overlap counted once. These rules do not move with the calendar and are not adjusted
   between runs. Any change to them is a new dataset version with its own gold files, never an edit
   inside a run.
2. **Diploma against bachelor's is judged by qualification level and by what the job asks for**, with
   different education systems in mind. The gold compares the level the CV names (school 1, diploma 2,
   bachelor 3, master 4, phd 5) with the level the job requirement names, and where the CV wording is
   ambiguous about the level the expected answer says so instead of assuming the higher one. A diploma
   that is a full bachelor-equivalent in one system is still recorded as a diploma here, because the CV
   says diploma; the reviewer's point is that the comparison is level against requirement, not the
   word alone.
3. **Unclear dates must produce no guessed years.** An entry whose dates cannot be read gets
   `months: null` and the CV total is null, and the expected experience answer for such a case is
   `unreadable`. The gold never fills in a number the CV does not support.

## Cases the gold cannot settle

Some cases sit on a line the gold itself cannot settle: the months are within
three of the years the job asks for, or the CV is a degree level below the
requirement, so how much credit that earns is a weights question. The offline
report marks those cases and reports accuracy on the settled cases separately.
The flag is computed from the gold facts, never from a prediction.

## Rebuilding

```
python3 evaluation/datasets/v2/build_v2.py      # rewrites cvs/, jobs/, gold/, cases.csv
python3 evaluation/run_offline.py               # free metrics, no model provider called
```

`build_v2.py` is deterministic: the same input gives byte-identical files. Do not
run it after a scoring run unless the gold is genuinely being corrected, because
it rewrites the frozen answers.
